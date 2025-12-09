from amaranth import *
from usb_protocol.types import USBRequestType, USBRequestRecipient

from luna.gateware.usb.usb2.request import USBRequestHandler
from luna.gateware.usb.stream import USBInStreamInterface
from luna.gateware.stream.generator import StreamSerializer


class PhysicalUARTACMRequestHandler(USBRequestHandler):
    """
    CDC ACM request handler for physical UART bridging.
    Handles SET_LINE_CODING, GET_LINE_CODING, and SET_CONTROL_LINE_STATE requests.
    
    This enables USB-UART bridge functionality similar to FTDI chips.
    """
    
    def __init__(self, if_num):
        super().__init__()
        
        self.if_num = if_num
        
        # Line coding parameters (exposed for UART PHY configuration)
        self.baud_rate = Signal(32, reset=115200)
        self.stop_bits = Signal(8, reset=0)   # 0=1 stop bit, 1=1.5, 2=2
        self.parity = Signal(8, reset=0)      # 0=none, 1=odd, 2=even, 3=mark, 4=space
        self.data_bits = Signal(8, reset=8)   # 5, 6, 7, 8, or 16
        
        # Strobe signal to indicate baud rate has been updated
        self.baud_rate_strobe = Signal()
        
        # Control line state (DTR, RTS)
        self.dtr = Signal()
        self.rts = Signal()
        
        # Internal signals
        self.request_done = Signal()

    def handle_set_line_coding(self, m, line_coding_bytes, byte_index):
        """Handle SET_LINE_CODING (0x20) - receive 7 bytes of line coding data."""
        rx = self.interface.rx
        
        # Receive data bytes (same pattern as TraceUSBHandler.handle_set_async_baudrate)
        m.d.comb += rx.ready.eq(byte_index < 7)
        with m.If(rx.next & rx.valid):
            with m.If(byte_index < 7):
                m.d.usb += [
                    line_coding_bytes[byte_index].eq(rx.payload),
                    byte_index.eq(byte_index + 1),
                ]
        
        # Acknowledge data reception
        with m.If(self.interface.rx_ready_for_response):
            m.d.comb += self.interface.handshakes_out.ack.eq(1)
        
        # When status phase is requested, store line coding and send ZLP
        with m.If(self.interface.status_requested):
            # Extract baud rate (first 4 bytes, little endian)
            new_baud_rate = Cat(line_coding_bytes[0], line_coding_bytes[1], 
                               line_coding_bytes[2], line_coding_bytes[3])
            
            # Only update if baud rate is non-zero
            with m.If(new_baud_rate != 0):
                m.d.usb += self.baud_rate.eq(new_baud_rate)
                m.d.comb += self.baud_rate_strobe.eq(1)
            
            # Store other parameters
            m.d.usb += [
                self.stop_bits.eq(line_coding_bytes[4]),
                self.parity.eq(line_coding_bytes[5]),
                self.data_bits.eq(line_coding_bytes[6]),
            ]
            
            m.d.comb += self.send_zlp()
            m.d.comb += self.request_done.eq(1)

    def handle_get_line_coding(self, m):
        """Handle GET_LINE_CODING (0x21) - send 7 bytes of line coding data."""
        # Connect transmitter to TX interface
        m.d.comb += self.transmitter.stream.attach(self.interface.tx)
        
        # Load current line coding into transmitter
        m.d.comb += [
            self.transmitter.data[0].eq(self.baud_rate[0:8]),
            self.transmitter.data[1].eq(self.baud_rate[8:16]),
            self.transmitter.data[2].eq(self.baud_rate[16:24]),
            self.transmitter.data[3].eq(self.baud_rate[24:32]),
            self.transmitter.data[4].eq(self.stop_bits),
            self.transmitter.data[5].eq(self.parity),
            self.transmitter.data[6].eq(self.data_bits),
        ]
        
        # Start transmission when data is requested
        m.d.comb += self.transmitter.start.eq(self.interface.data_requested)
        
        with m.If(self.interface.status_requested):
            m.d.comb += self.send_zlp()
            m.d.comb += self.request_done.eq(1)

    def handle_set_control_line_state(self, m):
        """Handle SET_CONTROL_LINE_STATE (0x22) - DTR/RTS control."""
        setup = self.interface.setup
        
        # Extract DTR (bit 0) and RTS (bit 1) from wValue
        m.d.usb += [
            self.dtr.eq(setup.value[0]),
            self.rts.eq(setup.value[1]),
        ]
        
        with m.If(self.interface.status_requested):
            m.d.comb += self.send_zlp()
            m.d.comb += self.request_done.eq(1)

    def handle_unhandled(self, m):
        """Stall unhandled requests."""
        interface = self.interface
        
        with m.If(interface.rx_ready_for_response | interface.data_requested | interface.status_requested):
            m.d.comb += [
                interface.handshakes_out.stall.eq(1),
                self.request_done.eq(1),
            ]

    def transition(self, m):
        """Handle state transitions - return to IDLE or dispatch new requests."""
        setup = self.interface.setup
        
        with m.If(self.request_done):
            m.next = 'IDLE'
        
        # Check if request targets our interface
        targeting_if = (setup.recipient == USBRequestRecipient.INTERFACE) & (setup.index[:8] == self.if_num)
        
        with m.If(setup.received & targeting_if):
            m.next = 'DISPATCH'

    def elaborate(self, platform):
        m = Module()
        
        # Stream serializer for GET_LINE_CODING response (7 bytes)
        m.submodules.transmitter = self.transmitter = StreamSerializer(
            data_length=7, domain='usb', stream_type=USBInStreamInterface
        )
        
        setup = self.interface.setup
        
        # Claim signal - tells USB stack we're handling this request
        m.d.comb += self.interface.claim.eq(
            (setup.recipient == USBRequestRecipient.INTERFACE) & 
            (setup.index[:8] == self.if_num)
        )
        
        # Storage for incoming line coding data (7 bytes)
        line_coding_bytes = Array([Signal(8, name=f"lc_{i}") for i in range(7)])
        byte_index = Signal(range(8))
        
        with m.FSM(domain='usb'):
            with m.State('IDLE'):
                self.transition(m)
            
            with m.State('DISPATCH'):
                m.next = 'UNHANDLED'
                m.d.usb += byte_index.eq(0)
                
                with m.If(setup.type == USBRequestType.CLASS):
                    with m.Switch(setup.request):
                        with m.Case(0x20):  # SET_LINE_CODING
                            m.next = 'SET_LINE_CODING'
                        with m.Case(0x21):  # GET_LINE_CODING
                            m.next = 'GET_LINE_CODING'
                        with m.Case(0x22):  # SET_CONTROL_LINE_STATE
                            m.next = 'SET_CONTROL_LINE_STATE'
            
            with m.State('SET_LINE_CODING'):
                self.handle_set_line_coding(m, line_coding_bytes, byte_index)
                self.transition(m)
            
            with m.State('GET_LINE_CODING'):
                self.handle_get_line_coding(m)
                self.transition(m)
            
            with m.State('SET_CONTROL_LINE_STATE'):
                self.handle_set_control_line_state(m)
                self.transition(m)
            
            with m.State('UNHANDLED'):
                self.handle_unhandled(m)
                self.transition(m)
        
        return m
