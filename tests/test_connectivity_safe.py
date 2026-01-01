
import unittest
from amaranth import *
from amaranth.sim import Simulator
from luna.gateware.stream import StreamInterface
from orbtrace.debug.cmsis_dap import CMSIS_DAP

class MockDBGIF:
    def __init__(self):
        self.addr32 = Signal(2)
        self.rnw = Signal()
        self.apndp = Signal()
        self.dwrite = Signal(32)
        self.dread = Signal(32)
        self.perr = Signal()
        self.go = Signal()
        self.done = Signal()
        self.ack = Signal(3)
        self.pinsin = Signal(16)
        self.pinsout = Signal(8)
        self.command = Signal(5)
        self.dev = Signal(3)
        self.is_jtag = Signal()
        self.swo = Signal()

class TestConnectivitySafe(unittest.TestCase):
    def test_connection_sequence_safe_mode(self):
        stream_in = StreamInterface()
        stream_out = StreamInterface()
        dbgif = MockDBGIF()
        is_v2 = Signal()
        
        # Instantiate with new features DISABLED (Safe Mode)
        dut = CMSIS_DAP(stream_in, stream_out, dbgif, is_v2, with_new_cmsis_dap=False)

        def send_packet(packet):
            yield stream_out.valid.eq(1)
            yield stream_out.first.eq(1)
            for i, byte in enumerate(packet):
                yield stream_out.payload.eq(byte)
                yield stream_out.last.eq(i == len(packet) - 1)
                yield
                while not (yield stream_out.ready):
                    yield
            yield stream_out.valid.eq(0)

        def receive_response(max_bytes=64):
            response = []
            print("  Waiting for response...", flush=True)
            for i in range(50): # Timeout after 50 cycles
                valid = yield stream_in.valid
                last = yield stream_in.last
                payload = yield stream_in.payload
                print(f"  RX Cycle {i}: valid={valid} last={last} payload=0x{payload:02x}", flush=True)
                
                if valid:
                    response.append(payload)
                    if last:
                        print("  Response complete.", flush=True)
                        break
                yield
            return response

        def dbgif_sim():
            yield dbgif.done.eq(0)
            while True:
                go = yield dbgif.go
                if go:
                    print("  [dbgif_sim] Saw GO=1, asserting DONE...", flush=True)
                    # Assert done
                    yield dbgif.done.eq(1)
                    # Wait for go to deassert
                    while (yield dbgif.go): yield
                    # Hold done for a bit longer to pass CDC
                    for _ in range(5): yield
                    yield dbgif.done.eq(0)
                    print("  [dbgif_sim] Transaction complete", flush=True)
                yield

        def bench():
            yield is_v2.eq(1)
            yield stream_out.valid.eq(0)
            yield stream_in.ready.eq(1)
            print("Starting bench...", flush=True)
            for i in range(10): 
                ready = yield stream_out.ready
                valid = yield stream_out.valid
                print(f"Cycle {i}: ready={ready}, valid={valid}", flush=True)
                yield

            # 1. DAP_Info: Capabilities (0xF0)
            # Expect: 0x00 0x01 0x03 (Status OK, Len 1, Cap: SWD+JTAG)
            print("Step 1: DAP_Info(Capabilities)")
            yield from send_packet([0x00, 0xF0]) 
            resp = yield from receive_response()
            print(f"Resp 1: {[hex(b) for b in resp]}")
            self.assertEqual(resp, [0x00, 0x01, 0x03])

            # 2. DAP_Connect: SWD (0x01)
            # Expect: 0x02 0x01 (Connect 0x01)
            print("Step 2: DAP_Connect(SWD)")
            yield from send_packet([0x02, 0x01])
            resp = yield from receive_response()
            print(f"Resp 2: {[hex(b) for b in resp]}")
            self.assertEqual(resp, [0x02, 0x01])

            # 3. DAP_SWJ_Clock: 100kHz (0x00, 0x18, 0x6A, 0x00)
            # Expect: 0x11 0x00 (OK)
            print("Step 3: DAP_SWJ_Clock")
            yield from send_packet([0x11, 0x00, 0x18, 0x6A, 0x00])
            resp = yield from receive_response()
            print(f"Resp 3: {[hex(b) for b in resp]}")
            self.assertEqual(resp, [0x11, 0x00])

            # 4. DAP_TransferConfigure: (0x00, 0x04, 0x00, 0x00, 0x00) -> Idle 0, Retry 4, Match 0
            # Expect: 0x04 0x00 (OK)
            print("Step 4: DAP_TransferConfigure")
            yield from send_packet([0x04, 0x00, 0x04, 0x00, 0x00, 0x00])
            resp = yield from receive_response()
            print(f"Resp 4: {[hex(b) for b in resp]}")
            self.assertEqual(resp, [0x04, 0x00])

            # 5. DAP_SWD_Configure: (0x00) -> Default
            # Expect: 0x13 0x00 (OK)
            print("Step 5: DAP_SWD_Configure")
            yield from send_packet([0x13, 0x00])
            resp = yield from receive_response()
            print(f"Resp 5: {[hex(b) for b in resp]}")
            self.assertEqual(resp, [0x13, 0x00])

             # Expect: 0x00 0x01 0x01 (Status OK, Len 1, Count 1)
            print("Step 6: DAP_Info(Packet Count)")
            yield from send_packet([0x00, 0xFE])
            resp = yield from receive_response()
            print(f"Resp 6: {[hex(b) for b in resp]}")
            # Check Header
            self.assertEqual(resp[0], 0x00)
            self.assertEqual(resp[1], 0x01) # Len 1 byte
            self.assertEqual(resp[2], 0x01) # Count 1
            
            # 7. Check if we can still execute a simple Transfer (IDR Read)
            # DAP_Transfer: Index 0, Count 1, Request (Read IDR)
            # This requires MockDBGIF to simulate ACK=OK and data
            # For now, just sending the command and checking if it doesn't crash/desync
            
            print("Step 7: DAP_Transfer (Dummy)")
            # 0x05 (ID), 0x00 (Index), 0x01 (Count), 0x02 (Read, AP, A3, A2=0) -> IDR?
            # Request byte: APnDP=1, RnW=1, A[3:2]=0 -> Read AP IDR at 0x0?
            
            # Just send invalid transfer to see response structure (should be NACK or similar if mock not responsive)
            # But ensure we parse it.
            # yield from send_packet([0x05, 0x00, 0x01, 0x02]) 
            # resp = yield from receive_response()
            # print(f"Resp 7: {[hex(b) for b in resp]}")
            
        sim = Simulator(dut)
        sim.add_clock(1e-6)
        sim.add_sync_process(bench)
        sim.add_sync_process(dbgif_sim)
        sim.run()

if __name__ == "__main__":
    unittest.main()
