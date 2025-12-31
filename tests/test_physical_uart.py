
import unittest
from amaranth import *
from amaranth.sim import Simulator

from usb_protocol.types import USBRequestType, USBRequestRecipient
from luna.gateware.usb.usb2.request import USBRequestHandler

# Import the DUT
from orbtrace.physical_uart_acm import PhysicalUARTACMRequestHandler


class MockUSBControlInterface:
    def __init__(self):
        self.setup = Record([
            ("type",      8),
            ("request",   8),
            ("value",    16),
            ("index",    16),
            ("length",   16),
            ("recipient", 5),
            ("received",  1),
        ])
        
        self.rx = Record([
            ("valid",   1),
            ("payload", 8),
            ("next",    1), # specific to StreamInterface? In LUNA it's usually valid/ready/payload. 
                            # But code uses rx.next? Let's check code.
        ])
        # Note: Code uses `rx.next` in `with m.If(rx.next & rx.valid):`.
        # In LUNA Stream, `ready` is input to Stream (consumer ready), `valid` is output from Stream (producer valid).
        # `rx` in ControlInterface is an OUT stream (Host -> Device). 
        # So Handler is Consumer. `rx.ready` should be driven by Handler?
        # But `rx.next` usually means "Consumer is consuming".
        # Let's check LUNA Stream definition usage in file.
        # Line 43: `with m.If(rx.next & rx.valid):`
        # This implies `rx.next` is a signal indicating transfer happening? 
        # Or is it `rx.ready`?
        # Code: `rx = self.interface.rx`
        # `rx` is a `StreamInterface` (usually).
        # `StreamInterface` has `valid`, `ready`, `payload`, `first`, `last`.
        # `next` is a helper property `valid & ready`.
        # So I need to mock `rx` as an object with `valid`, `ready`, `payload` signals.

        # Mock rx/tx as Records to support 'attach' and subscription
        # LUNA StreamInterface structure
        stream_layout = [
            ("valid",   1),
            ("ready",   1),
            ("first",   1),
            ("last",    1),
            ("payload", 8),
        ]

        self.rx = Record(stream_layout)
        self.tx = Record(stream_layout)

        # Add 'next' property to rx/tx to mimic StreamInterface convenience
        # We can't easily add properties to Record instances without subclassing or wrapping.
        # But 'rx.next' is used in the code: `rx.next & rx.valid` via attribute access.
        # Amaranth Record supports attribute access.
        # But `rx.next` is NOT a signal in the Record, it's a computed property in StreamInterface.
        # The code under test uses `rx.next`.
        # So I MUST subclass Record or monkeypatch it.
        
        class MockStreamRecord(Record):
            @property
            def next(self):
                return self.valid & self.ready

        self.rx = MockStreamRecord(stream_layout)
        self.tx = MockStreamRecord(stream_layout)


        self.handshakes_out = Record([
            ("ack",   1),
            ("nack",  1),
            ("stall", 1),
        ])

        self.claim = Signal()
        self.status_requested = Signal()
        self.data_requested = Signal()
        self.rx_ready_for_response = Signal()


class TestPhysicalUARTACM(unittest.TestCase):
    def test_handler(self):
        if_num = 0
        dut = PhysicalUARTACMRequestHandler(if_num=if_num)
        
        # Manually attach mock interface
        mock_if = MockUSBControlInterface()
        dut.interface = mock_if
        
        def bench():
            # Initial state
            yield mock_if.setup.received.eq(0)
            yield mock_if.rx.valid.eq(0)
            yield mock_if.rx.first.eq(0)
            yield mock_if.rx.last.eq(0)
            yield mock_if.tx.ready.eq(0)
            yield mock_if.status_requested.eq(0)
            yield mock_if.data_requested.eq(0)
            yield mock_if.rx_ready_for_response.eq(0)
            
            # Reset values
            yield dut.baud_rate.eq(115200)

            # Wait a few cycles
            for _ in range(5): yield

            # =========================================================
            # Test 1: SET_LINE_CODING (0x20)
            # =========================================================
            print("Testing SET_LINE_CODING...")
            
            # Setup Packet: Type=Class, Request=0x20, Value=0, Index=if_num, Length=7
            yield mock_if.setup.type.eq(USBRequestType.CLASS)
            yield mock_if.setup.recipient.eq(USBRequestRecipient.INTERFACE)
            yield mock_if.setup.request.eq(0x20)
            yield mock_if.setup.value.eq(0)
            yield mock_if.setup.index.eq(if_num)
            yield mock_if.setup.length.eq(7)
            yield mock_if.setup.received.eq(1)
            
            yield
            yield mock_if.setup.received.eq(0)
            yield
            
            # Check if claimed
            claimed = yield mock_if.claim
            self.assertTrue(claimed, "Handler should claim SET_LINE_CODING for its interface")

            # Data Phase (OUT)
            # Send 7 bytes: 9600 baud, 1 stop bit, No parity, 8 data bits.
            # 9600 = 0x2580 -> LE: 80 25 00 00
            # Format: [80, 25, 00, 00, 00, 00, 08]
            payload_data = [0x80, 0x25, 0x00, 0x00, 0x00, 0x00, 0x08]
            
            # The handler should accept data.
            # Set rx.ready to simulate USB framework being ready to transfer
            yield mock_if.rx.ready.eq(1)
            for i, byte in enumerate(payload_data):
                yield mock_if.rx.valid.eq(1)
                yield mock_if.rx.payload.eq(byte)
                yield
            
            yield mock_if.rx.valid.eq(0)
            yield mock_if.rx.ready.eq(0)

            # Status Phase - Host requests status (IN ZLP)
            yield mock_if.status_requested.eq(1)
            yield
            yield mock_if.status_requested.eq(0)
            yield
            
            # Check baud rate
            current_baud = yield dut.baud_rate
            print(f"Baud rate: {current_baud}")
            self.assertEqual(current_baud, 9600, "Baud rate should be updated to 9600")
            
            # =========================================================
            # Test 2: GET_LINE_CODING (0x21)
            # =========================================================
            print("Testing GET_LINE_CODING...")
            
            # Setup Packet: Type=Class, Request=0x21
            yield mock_if.setup.type.eq(USBRequestType.CLASS)
            yield mock_if.setup.recipient.eq(USBRequestRecipient.INTERFACE)
            yield mock_if.setup.request.eq(0x21)
            yield mock_if.setup.value.eq(0)
            yield mock_if.setup.index.eq(if_num)
            yield mock_if.setup.length.eq(7)
            yield mock_if.setup.received.eq(1)
            
            yield
            yield mock_if.setup.received.eq(0)
            yield
            
            yield mock_if.data_requested.eq(1)
            yield
            yield mock_if.data_requested.eq(0)
            
            # Receive data from DUT (mock_if.tx)
            # We expect 7 bytes matching what we set (9600, 1 stop, None, 8)
            expected_data = [0x80, 0x25, 0x00, 0x00, 0x00, 0x00, 0x08]
            received_data = []
            
            for _ in range(7):
                yield mock_if.tx.ready.eq(1)
                yield
                # Wait for valid
                while not (yield mock_if.tx.valid):
                    yield
                
                val = (yield mock_if.tx.payload)
                received_data.append(val)
            
            yield mock_if.tx.ready.eq(0)
            
            # Status phase (OUT ZLP)
            yield mock_if.status_requested.eq(1)
            yield
            yield mock_if.status_requested.eq(0)
            yield
            
            print(f"Received Line Coding: {[hex(x) for x in received_data]}")
            self.assertEqual(received_data, expected_data, "GET_LINE_CODING should return set values")

            # =========================================================
            # Test 3: SET_CONTROL_LINE_STATE (0x22)
            # =========================================================
            print("Testing SET_CONTROL_LINE_STATE...")
            
            # DTR=1, RTS=1 -> Value=0x03
            yield mock_if.setup.type.eq(USBRequestType.CLASS)
            yield mock_if.setup.recipient.eq(USBRequestRecipient.INTERFACE)
            yield mock_if.setup.request.eq(0x22)
            yield mock_if.setup.value.eq(0x03)
            yield mock_if.setup.index.eq(if_num)
            yield mock_if.setup.length.eq(0)
            yield mock_if.setup.received.eq(1)
            
            yield
            yield mock_if.setup.received.eq(0)
            yield
            
            # Status phase (IN ZLP)
            yield mock_if.status_requested.eq(1)
            yield
            yield mock_if.status_requested.eq(0)
            yield
            
            dtr = yield dut.dtr
            rts = yield dut.rts
            print(f"DTR: {dtr}, RTS: {rts}")
            
            self.assertEqual(dtr, 1, "DTR should be set")
            self.assertEqual(rts, 1, "RTS should be set")

        sim = Simulator(dut)
        sim.add_clock(1e-6, domain="usb")
        sim.add_sync_process(bench, domain="usb")
        sim.run()

if __name__ == "__main__":
    unittest.main()
