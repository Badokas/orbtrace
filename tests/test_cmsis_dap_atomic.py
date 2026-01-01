
import unittest
import sys
from amaranth import *
from amaranth.sim import Simulator
from luna.gateware.stream import StreamInterface
from orbtrace.debug.cmsis_dap import CMSIS_DAP, DAP_Info, DAP_HostStatus, DAP_ExecuteCommands, DAP_QueueCommands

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

class TestCMSISDAPAtomic(unittest.TestCase):
    def test_execute_commands(self):
        stream_in = StreamInterface()
        stream_out = StreamInterface()
        dbgif = MockDBGIF()
        is_v2 = Signal()

        dut = CMSIS_DAP(stream_in, stream_out, dbgif, is_v2, with_new_cmsis_dap=True)

        def bench():
            yield is_v2.eq(1)
            yield stream_out.valid.eq(0)
            yield stream_in.ready.eq(1)
            for _ in range(10): yield

            packet = [0x7F, 0x02, 0x00, 0xF0, 0x01, 0x00, 0x00]
            yield stream_out.valid.eq(1)
            yield stream_out.first.eq(1)
            for i, byte in enumerate(packet):
                yield stream_out.payload.eq(byte)
                yield stream_out.last.eq(i == len(packet) - 1)
                yield
                while not (yield stream_out.ready):
                    yield
            yield stream_out.valid.eq(0)
            yield stream_out.first.eq(0)
            yield stream_out.last.eq(0)

            response = []
            for _ in range(200):
                if (yield stream_in.valid):
                    response.append((yield stream_in.payload))
                    if (yield stream_in.last):
                        break
                yield
            
            print(f"ExecuteCommands Response: {[hex(b) for b in response]} bits={len(response)}")
            self.assertEqual(len(response), 7)
            self.assertEqual(response[0], 0x7F)
            self.assertEqual(response[1], 0x02)

        sim = Simulator(dut)
        sim.add_clock(1e-6)
        sim.add_sync_process(bench)
        sim.run()

    def test_queue_commands(self):
        stream_in = StreamInterface()
        stream_out = StreamInterface()
        dbgif = MockDBGIF()
        is_v2 = Signal()

        dut = CMSIS_DAP(stream_in, stream_out, dbgif, is_v2, with_new_cmsis_dap=True)

        def bench():
            yield is_v2.eq(1)
            yield stream_out.valid.eq(0)
            yield stream_in.ready.eq(1)
            for _ in range(10): yield

            packet1 = [0x7E, 0x01, 0x00, 0xF0]
            yield stream_out.valid.eq(1)
            yield stream_out.first.eq(1)
            for i, byte in enumerate(packet1):
                yield stream_out.payload.eq(byte)
                yield stream_out.last.eq(i == len(packet1) - 1)
                yield
                while not (yield stream_out.ready):
                    yield
            yield stream_out.valid.eq(0)

            response1 = []
            for _ in range(50):
                if (yield stream_in.valid):
                    response1.append((yield stream_in.payload))
                    if (yield stream_in.last): break
                yield
            print(f"QueueCommands 1 Response: {[hex(b) for b in response1]}")
            self.assertEqual(response1, [0x7E, 0x00])
            
            for _ in range(10): yield

            packet2 = [0x00, 0xFE]
            yield stream_out.valid.eq(1)
            yield stream_out.first.eq(1)
            for i, byte in enumerate(packet2):
                yield stream_out.payload.eq(byte)
                yield stream_out.last.eq(i == len(packet2) - 1)
                yield
                while not (yield stream_out.ready):
                    yield
            yield stream_out.valid.eq(0)

            # Track rxBlock content
            response2 = []
            for cycle in range(50):
                execState = (yield dut.execState)
                txLen = (yield dut.txLen)
                rxBlock = (yield dut.rxBlock)
                rxB0 = rxBlock & 0xFF
                rxB1 = (rxBlock >> 8) & 0xFF
                
                if cycle < 30:
                    print(f"C{cycle}: st={execState}, txLen={txLen}, rxB[0]={hex(rxB0)}, rxB[1]={hex(rxB1)}")
                
                valid = (yield stream_in.valid)
                if valid:
                    val = (yield stream_in.payload)
                    last = (yield stream_in.last)
                    response2.append(val)
                    print(f"C{cycle}: RX {hex(val)} (last={last})")
                    if last: break
                yield
            
            print(f"Triggered Queue Response: {[hex(b) for b in response2]}")

        sim = Simulator(dut)
        sim.add_clock(1e-6)
        sim.add_sync_process(bench)
        sim.run()

if __name__ == "__main__":
    unittest.main()
