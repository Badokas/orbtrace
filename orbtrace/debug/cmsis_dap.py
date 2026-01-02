from amaranth                import *
from .dbgIF                  import DBGIF
from ..git_version           import get_version

# Principle of operation
# ======================
#
# This module takes frames from the stream handler, parses them and sends them to the dbgif below for
# processing. In general this layer avoids doing any manipulation of the line, that is all handled
# below, with the intention of being able to replace cmsis-dap with another dap controller if
# needed.
#
# Communication with the dbgif is via a register and flag mechanism. Registers are filled with the
# appropriate information, then 'go' is set. When the dbgif accepts the command it drops 'done'
# and this layer can then release 'go'. When the command finishes 'done' is set true again.
#
# Default configuration information
# =================================

DAP_CONNECT_DEFAULT      = 1                # Default connect is SWD
DAP_PROTOCOL_STRING_LEN  = 5
DAP_PROTOCOL_STRING      = Cat(C(DAP_PROTOCOL_STRING_LEN+1,8),C(ord('2'),8),C(ord('.'),8),C(ord('1'),8),C(ord('.'),8),C(ord('0'),8),C(0,8)) # Protocol version V2.1.0
DAP_VERSION_STRING_LEN   = len(get_version().encode('utf-8'))
DAP_VERSION_STRING       = Cat(C(DAP_VERSION_STRING_LEN+1,8), *(C(c, 8) for c in get_version().encode('utf-8')), C(0,8))
# Capabilities bits:
# Bit 0: SWD supported
# Bit 1: JTAG supported
# Bit 2: SWO UART mode supported
# Bit 3: SWO Manchester mode supported
# Bit 4: Atomic commands supported
# Bit 5: Test Domain Timer supported
# Bit 6: SWO Streaming Trace supported
DAP_CAPABILITIES         = 0x1F             # JTAG, SWD, SWO UART, SWO Manchester, Atomic Commands
DAP_TD_TIMER_FREQ        = 0x3B9ACA00       # 1uS resolution timer
DAP_MAX_PACKET_COUNT     = 1                # 1 max packet count
DAP_V1_MAX_PACKET_SIZE   = 64
DAP_V2_MAX_PACKET_SIZE   = 508
MAX_MSG_LEN              = DAP_V2_MAX_PACKET_SIZE

# SWO Transport modes
SWO_TRANSPORT_NONE       = 0                # SWO transport disabled
SWO_TRANSPORT_DATA       = 1                # SWO data via DAP_SWO_Data command
SWO_TRANSPORT_WINUSB     = 2                # SWO data via separate USB endpoint (not supported here)

# SWO Capture modes
SWO_MODE_OFF             = 0                # SWO capture disabled
SWO_MODE_UART            = 1                # SWO UART mode (NRZ)
SWO_MODE_MANCHESTER      = 2                # SWO Manchester mode

# SWO Status bits
SWO_STATUS_CAPTURE_ACTIVE = 0x01            # Bit 0: Capture active
SWO_STATUS_CAPTURE_PAUSED = 0x02            # Bit 1: Capture paused (not used)
SWO_STATUS_STREAM_ERROR   = 0x40            # Bit 6: Stream error
SWO_STATUS_OVERRUN        = 0x80            # Bit 7: Buffer overrun

# SWO buffer size (bytes available for DAP_SWO_Data)
SWO_BUFFER_SIZE          = 4096

# CMSIS-DAP Protocol Messages
# ===========================

DAP_Info                 = 0x00
DAP_HostStatus           = 0x01
DAP_Connect              = 0x02
DAP_Disconnect           = 0x03
DAP_TransferConfigure    = 0x04
DAP_Transfer             = 0x05
DAP_TransferBlock        = 0x06
DAP_TransferAbort        = 0x07
DAP_WriteABORT           = 0x08
DAP_Delay                = 0x09
DAP_ResetTarget          = 0x0a
DAP_SWJ_Pins             = 0x10
DAP_SWJ_Clock            = 0x11
DAP_SWJ_Sequence         = 0x12
DAP_SWD_Configure        = 0x13
DAP_JTAG_Sequence        = 0x14
DAP_JTAG_Configure       = 0x15
DAP_JTAG_IDCODE          = 0x16
DAP_SWO_Transport        = 0x17
DAP_SWO_Mode             = 0x18
DAP_SWO_Baudrate         = 0x19
DAP_SWO_Control          = 0x1a
DAP_SWO_Status           = 0x1b
DAP_SWO_Data             = 0x1c
DAP_SWD_Sequence         = 0x1d
DAP_SWO_ExtendedStatus   = 0x1e
DAP_ExecuteCommands      = 0x7f

DAP_QueueCommands        = 0x7e
DAP_Invalid              = 0xff

# Commands to the dbgIF
# =====================

CMD_RESET                = 0
CMD_PINS_WRITE           = 1
CMD_TRANSACT             = 2
CMD_SET_SWD              = 3
CMD_SET_JTAG             = 4
CMD_SET_SWJ              = 5
CMD_SET_JTAG_CFG         = 6
CMD_SET_CLK              = 7
CMD_SET_SWD_CFG          = 8
CMD_WAIT                 = 9
CMD_CLR_ERR              = 10
CMD_SET_RST_TMR          = 11
CMD_SET_TFR_CFG          = 12
CMD_JTAG_GET_ID          = 13
CMD_JTAG_RESET           = 14

# dbgIF ACK Codes
# ===============
ACK_OK                   = 1
ACK_WAIT                 = 2
ACK_ERROR                = 4

# TODO/Done
# =========

# DAP_Info               : Done
# DAP_Hoststatus         : Done (But not tied to h/w)
# DAP_Connect            : Done
# DAP_Disconnect         : Done
# DAP_WriteABORT         : Done
# DAP_Delay              : Done
# DAP_ResetTarget        : Done
# DAP_SWJ_Pins           : Done
# DAP_SWJ_Clock          : Done
# DAP_SWJ_Sequence       : Done
# DAP_SWD_Configure      : Done
# DAP_SWD_Sequence       : Done
# DAP_SWO_Transport      : Done
# DAP_SWO_Mode           : Done
# DAP_SWO_Baudrate       : Done
# DAP_SWO_Control        : Done
# DAP_SWO_Status         : Done
# DAP_SWO_ExtendedStatus : Done
# DAP_SWO_Data           : Done (returns empty data - actual SWO data goes via trace endpoint)
# DAP_JTAG_Sequence      : Done
# DAP_JTAG_Configure     : Done
# DAP_JTAG_IDCODE        : Done
# DAP_Transfer_Configure : Done
# DAP_Transfer           : Done (Masking & Match done, not tested)
# DAP_TransferBlock      : Done
# DAP_TransferAbort      : Done
# DAP_ExecuteCommands    : Done (Atomic command execution)
# DAP_QueueCommands      : Done (Atomic command queuing)

# This is the RAM used to store responses before they are sent back to the host
# =============================================================================

class WideRam(Elaboratable):
    def __init__(self):
        self.adr   = Signal(range((MAX_MSG_LEN//4)))
        self.dat_r = Signal(32)
        self.dat_w = Signal(32)
        self.we    = Signal()
        self.mem   = Memory(width=32, depth=MAX_MSG_LEN//4)

    def elaborate(self, platform):
        m = Module()
        m.submodules.rdport = rdport = self.mem.read_port()
        m.submodules.wrport = wrport = self.mem.write_port()
        m.d.comb += [
            rdport.addr.eq(self.adr),
            wrport.addr.eq(self.adr),
            self.dat_r.eq(rdport.data),
            wrport.data.eq(self.dat_w),
            wrport.en.eq(self.we),
        ]
        return m

# RAM for storing queued commands (for DAP_QueueCommands/DAP_ExecuteCommands)
# ===========================================================================

# Maximum queue depth - supports multiple packets worth of commands
QUEUE_DEPTH              = 2048             # Bytes for command queue
QUEUE_RESP_DEPTH         = 2048             # Bytes for response queue

class ByteRam(Elaboratable):
    def __init__(self, depth):
        self.depth = depth
        self.adr   = Signal(range(depth))
        self.dat_r = Signal(8)
        self.dat_w = Signal(8)
        self.we    = Signal()
        self.mem   = Memory(width=8, depth=depth)

    def elaborate(self, platform):
        m = Module()
        m.submodules.rdport = rdport = self.mem.read_port()
        m.submodules.wrport = wrport = self.mem.write_port()
        m.d.comb += [
            rdport.addr.eq(self.adr),
            wrport.addr.eq(self.adr),
            self.dat_r.eq(rdport.data),
            wrport.data.eq(self.dat_w),
            wrport.en.eq(self.we),
        ]
        return m

# This is the CMSIS-DAP handler itself
# ====================================

class CMSIS_DAP(Elaboratable):
    def __init__(self, streamIn, streamOut, dbgif, v2Indication, with_new_cmsis_dap=False):
        self.with_new_cmsis_dap = with_new_cmsis_dap
        # External interface (generally LEDs)
        self.running        = Signal()       # Flag for if target is running
        self.connected      = Signal()       # Flag for if target is connected
        self.can            = Signal()       # Canary

        # Nature of the USB connection
        self.isV2           = v2Indication
        self.streamIn       = streamIn
        self.streamOut      = streamOut

        # Receive block construction
        self.rxBlock        = Signal( 7*8 )  # Longest message we pickup is 6 bytes + command
        self.rxLen          = Signal(3)      # Rxlen to pick up
        self.rxedLen        = Signal(3)      # Rxlen picked up so far

        # Transmit block construction
        self.txBlock        = Signal( 32*8 ) # Response to be returned
        self.txLen          = Signal(range(MAX_MSG_LEN))     # Length of response to be returned
        self.txedLen        = Signal(range(MAX_MSG_LEN))     # Length of response that has been returned so far
        self.busy           = Signal()       # Indicator that we can't receive stream traffic at the moment

        # Support for block transfer mechanism
        self.tfr_txb        = Signal(4)      # TFR State machine index (12 states)

        # Support for SWJ_Sequence
        self.transferSCount = Signal(8)      # Number of transfers
        self.swj_txb        = Signal(2)      # SWJ State machine index (4 states)
        self.swjbcount      = Signal(3)      # Swjbcount in transmission sequence

        # Support for Sequence (Covers both JTAG and SWD cases)
        self.seq_txb        = Signal(4)      # SWD State machine index (9 states)
        self.seqOut         = Signal(8)      # Data to go out
        self.seqIn          = Signal(8)      # Data to come in
        self.seqPendingTX   = Signal(8)      # Data to be sent out
        self.seqckCycles    = Signal(6)      # Number of TCK cycles
        self.seqIsRead      = Signal()       # Flag indicating this a read
        self.bitCount       = Signal(3)      # Bits of the byte going in or out (we rely on the wrap, so 3 bits)
        self.seqCount       = Signal(8)      # Number of sequences that follow

        # Support for JTAG_Configure
        self.jtag_ircount   = Signal(5)      # Count of bits for IR devices in chain
        self.isJTAG         = Signal()       # Indicator that this is JTAG and not SWD

        # Support for DAP_Transfer
        self.transferTCount = Signal(8)      # Number of transfers
        self.mask           = Signal(32)     # Match mask register
        self.retries        = Signal(16)     # Retry counter for WAIT
        self.matchretries   = Signal(16)     # Retry counter for Value Matching
        self.tfrReq         = Signal(8)      # Transfer request from controller
        self.tfrData        = Signal(32)     # Transfer data from controller
        self.readAgain      = Signal()       # Need an extra swd read to collect valid data
        self.readDelay      = Signal()       # We are doing a posted read
        self.readIgnore     = Signal()       # Don't swallow this data, we're starting to post
        self.PendPayload    = Signal(8)      # Delayed command as a result of coming out of post

        # Support for DAP_Transfer_Block
        self.tfB_txb        = Signal(4)      # TFR Block State machine index (12 states)
        self.Bretries       = Signal(16)     # Retry counter for WAIT
        self.transferBCount = Signal(16)     # Number of transfers 1..65535
        self.readBDelay     = Signal()       # We are doing a posted read
        self.readBIgnore    = Signal()       # Don't swallow this data, we're starting to post

        # Support for RESP_Transfer_Complete
        self.txb            = Signal(4)      # Transfer complete state machine (8 states)
        self.transferCCount = Signal(16)     # Number of transfers 1..65535

        # CMSIS-DAP Configuration info
        self.waitRetry      = Signal(16,reset=4096) # Number of transfer retries after WAIT response
        self.matchRetry     = Signal(16,reset=16)   # Number of retries on reads with Value Match in DAP_Transfer

        # SWO Configuration and State
        self.swoTransport   = Signal(8)      # SWO transport mode (0=None, 1=Data cmd, 2=WinUSB)
        self.swoMode        = Signal(8)      # SWO capture mode (0=Off, 1=UART, 2=Manchester)
        self.swoBaudrate    = Signal(32, reset=1000000)  # SWO baudrate (default 1MHz)
        self.swoActive      = Signal()       # SWO capture is active
        self.swoOverrun     = Signal()       # SWO buffer overrun occurred

        # SWO output signals (directly exposed for external connection)
        self.swo_mode_out       = Signal(8)      # Current SWO mode for trace core
        self.swo_baudrate_out   = Signal(32)     # Current SWO baudrate for trace core
        self.swo_mode_strobe    = Signal()       # Strobe when mode changes
        self.swo_baudrate_strobe = Signal()      # Strobe when baudrate changes

        # Support for DAP_ExecuteCommands and DAP_QueueCommands (Atomic Commands)
        self.queueActive    = Signal()       # Flag indicating we're in queue mode
        self.queueWrPtr     = Signal(range(QUEUE_DEPTH))     # Write pointer for command queue
        self.queueRdPtr     = Signal(range(QUEUE_DEPTH))     # Read pointer for command queue
        self.respWrPtr      = Signal(range(QUEUE_RESP_DEPTH)) # Write pointer for response queue
        self.respRdPtr      = Signal(range(QUEUE_RESP_DEPTH)) # Read pointer for response queue
        self.execNumCmd     = Signal(8)      # Number of commands to execute in current packet
        self.execCmdCount   = Signal(8)      # Commands executed so far in current packet
        self.execState      = Signal(8)      # State machine for execute/queue processing
        self.queuePackets   = Signal(8)      # Number of queued packets
        self.savedRxBlock   = Signal(7*8)    # Saved rxBlock for nested command processing
        self.savedRxLen     = Signal(3)      # Saved rxLen
        self.savedRxedLen   = Signal(3)      # Saved rxedLen
        self.execFromQueue  = Signal()       # Flag indicating we're executing from queue
        self.respPktStart   = Signal(range(QUEUE_RESP_DEPTH)) # Start of current response packet
        self.respPktCmdCnt  = Signal(8)      # Command count for current response packet
        self.dispatcher_return = Signal(2)   # 0=Standard, 1=ExecuteCommands, 2=ExecuteQueued

        self.dbgif      = dbgif

    # ----------------------------------------------------------------------------------
    def RESP_Invalid(self, m):
        # Simply transmit an 'invalid' packet back
        m.d.sync += [
            self.txBlock.word_select(self.txLen, 8).eq(C(DAP_Invalid,8)),
            self.txLen.eq(self.txLen + 1)
        ]
        m.next = 'COMPLETE_COMMAND'
    # ----------------------------------------------------------------------------------
    def RESP_Info(self, m):
        # <b:0x00> <b:requestId>
        # Transmit requested information packet back
        m.next = 'COMPLETE_COMMAND'

        with m.Switch(self.rxBlock.word_select(1,8)):
            # These cases are not implemented in this gateware
            # Get the Vendor ID, Product ID, Serial Number, Target Device Vendor, Target Device Name,
            # Target Board Vendor, Target Board Name
            with m.Case(0x01, 0x02, 0x03, 0x05, 0x06, 0x07, 0x08):
                m.d.sync += [ self.txBlock.word_select(self.txLen, 8).eq(0), self.txLen.eq(self.txLen + 1) ]
            with m.Case(0x04): # Get the CMSIS-DAP Firmware Version (string)
                m.d.sync += [ self.txBlock.bit_select(self.txLen*8, (1 + DAP_PROTOCOL_STRING_LEN)*8).eq(DAP_PROTOCOL_STRING),
                              self.txLen.eq(self.txLen + 1 + DAP_PROTOCOL_STRING_LEN) ]
            with m.Case(0x09): # Get the Product Firmware version (string)
                m.d.sync += [ self.txBlock.bit_select(self.txLen*8, (1 + DAP_VERSION_STRING_LEN)*8).eq(DAP_VERSION_STRING),
                              self.txLen.eq(self.txLen + 1 + DAP_VERSION_STRING_LEN)  ]
            with m.Case(0xF0): # Get information about the Capabilities (BYTE) of the Debug Unit
                capabilities = Signal(8)
                m.d.comb += capabilities.eq(Mux(self.with_new_cmsis_dap, DAP_CAPABILITIES, 0x03)) # 0x03 = JTAG and SWD only
                m.d.sync+=[self.txBlock.word_select(self.txLen, 8).eq(1),
                           self.txBlock.word_select(self.txLen + 1, 8).eq(capabilities),
                           self.txLen.eq(self.txLen + 2)]
            with m.Case(0xF1): # Get information about the Test Domain Timer Frequency (WORD)
                m.d.sync += [ self.txBlock.word_select(self.txLen,8).eq(4),
                           self.txBlock.bit_select((self.txLen+1)*8, 32).eq(DAP_TD_TIMER_FREQ),
                           self.txLen.eq(self.txLen + 5) ]
            with m.Case(0xFD): # Get the SWO Trace Buffer Size (WORD)
                m.d.sync += [ self.txBlock.word_select(self.txLen,8).eq(4),
                           self.txBlock.bit_select((self.txLen+1)*8, 32).eq(SWO_BUFFER_SIZE),
                           self.txLen.eq(self.txLen + 5) ]
            with m.Case(0xFE): # Get the maximum Packet Count (BYTE)
                m.d.sync+=[self.txBlock.word_select(self.txLen, 8).eq(1),
                           self.txBlock.word_select(self.txLen+1, 8).eq(DAP_MAX_PACKET_COUNT),
                           self.txLen.eq(self.txLen + 2)]
            with m.Case(0xFF): # Get information about the Max Packet Size (SHORT)
                with m.If(self.isV2):
                    m.d.sync += [ self.txBlock.word_select(self.txLen,8).eq(2),
                               self.txBlock.bit_select((self.txLen+1)*8, 16).eq(DAP_V2_MAX_PACKET_SIZE),
                               self.txLen.eq(self.txLen + 3) ]
                with m.Else():
                    m.d.sync += [ self.txBlock.word_select(self.txLen,8).eq(2),
                               self.txBlock.bit_select((self.txLen+1)*8, 16).eq(DAP_V1_MAX_PACKET_SIZE),
                               self.txLen.eq(self.txLen + 3) ]
            with m.Default():
                m.next = 'Error'
    # ----------------------------------------------------------------------------------
    def RESP_Not_Implemented(self, m):
        # Return 0xFF as status for unimplemented commands
        m.d.sync += [
            self.txBlock.word_select(self.txLen, 8).eq(0xFF),
            self.txLen.eq(self.txLen + 1)
        ]
        m.next = 'COMPLETE_COMMAND'
    # ----------------------------------------------------------------------------------
    def RESP_HostStatus(self, m):
        # <b:0x01> <b:type> <b:status>
        # Set LEDs for condition of debugger
        m.next = 'COMPLETE_COMMAND'

        with m.Switch(self.rxBlock.word_select(1,8)):
            with m.Case(0x00): # Connect LED
                m.d.sync += [
                    self.connected.eq(self.rxBlock.word_select(2,8) == 1),
                    self.txBlock.word_select(self.txLen, 8).eq(0),
                    self.txLen.eq(self.txLen + 1)
                ]
            with m.Case(0x01): # Running LED
                m.d.sync += [
                    self.running.eq(self.rxBlock.word_select(2,8) == 1),
                    self.txBlock.word_select(self.txLen, 8).eq(0),
                    self.txLen.eq(self.txLen + 1)
                ]
            with m.Default():
                m.next = 'Error'
    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    def RESP_Connect_Setup(self, m):
        # <b:0x02> <b:Port>
        # Perform connect operation
        m.next = 'Error'

        if (DAP_CAPABILITIES&(1<<0)):
            # SWD mode is permitted
            with m.If ((((self.rxBlock.word_select(1,8))==0) & (DAP_CONNECT_DEFAULT==1)) |
                       ((self.rxBlock.word_select(1,8))==1)):
                m.d.sync += [
                    self.txBlock.word_select(self.txLen, 8).eq(C(1, 8)),
                    self.txLen.eq(self.txLen + 1),
                    self.dbgif.command.eq(CMD_SET_SWD),
                    self.isJTAG.eq(0),
                    self.dbgif.go.eq(1)
                    ]
                m.next = 'DAP_Wait_Connect_Done'

        if (DAP_CAPABILITIES&(1<<1)):
            with m.If ((((self.rxBlock.word_select(1,8))==0) & (DAP_CONNECT_DEFAULT==2)) |
                       ((self.rxBlock.word_select(1,8))==2)):
                m.d.sync += [
                    self.txBlock.word_select(self.txLen, 8).eq(C(2, 8)),
                    self.txLen.eq(self.txLen + 1),
                    self.dbgif.command.eq(CMD_SET_JTAG),
                    self.isJTAG.eq(1),
                    self.dbgif.go.eq(1)
                    ]
                m.next = 'DAP_Wait_Connect_Done'

    def RESP_Wait_Connect_Done(self, m):
        # Generic wait for inferior to process command
        with m.If((self.dbgif.go==1) & (self.dbg_done==0)):
            m.d.sync+=self.dbgif.go.eq(0)
        with m.If((self.dbgif.go==0) & (self.dbg_done==1)):
            m.next='COMPLETE_COMMAND'
    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    def RESP_Wait_Done(self, m):
        # Generic wait for inferior to process command
        with m.If((self.dbgif.go==1) & (self.dbg_done==0)):
            m.d.sync+=self.dbgif.go.eq(0)
        with m.If((self.dbgif.go==0) & (self.dbg_done==1)):
            m.d.sync += [
                self.txBlock.word_select(self.txLen, 8).eq(Mux(self.dbgif.perr,0xff,0)),
                self.txLen.eq(self.txLen + 1)
            ]
            m.next='COMPLETE_COMMAND'
    # ----------------------------------------------------------------------------------
    def RESP_Disconnect(self, m):
        # <b:0x03>
        # Perform disconnect
        m.d.sync += [
            self.running.eq(0),
            self.connected.eq(0),
            self.isJTAG.eq(1),
            self.txBlock.word_select(self.txLen, 8).eq(0),
            self.txLen.eq(self.txLen + 1)
        ]
        m.next = 'COMPLETE_COMMAND'
    # ----------------------------------------------------------------------------------
    def RESP_WriteABORT(self, m):
        # <b:0x08> <b:DapIndex> <w:AbortCode>
        # Post abort code to register
        # TODO: Add ABORT for JTAG
        m.d.sync += [
            self.dbgif.command.eq(CMD_TRANSACT),
            self.dbgif.apndp.eq(0),
            self.dbgif.rnw.eq(0),
            self.dbgif.addr32.eq(0),
            self.dbgif.dwrite.eq(self.rxBlock.bit_select(16,32)),
            self.dbgif.go.eq(1)
        ]

        m.next='DAP_Wait_Done'
    # ----------------------------------------------------------------------------------
    def RESP_Delay(self, m):
        # <b:0x09> <s:Delay>
        # Delay for programmed number of uS
        m.d.sync += [
            self.dbgif.dwrite.eq( Cat(self.rxBlock.bit_select(8,16), C(0,16))),
            self.dbgif.command.eq( CMD_WAIT ),
            self.dbgif.go.eq(1)
        ]
        m.next='DAP_Wait_Done'
    # ----------------------------------------------------------------------------------
    def RESP_ResetTarget(self, m):
        # <b:0x0A>
        # Reset the target
        m.d.sync += [
            self.txBlock.word_select(self.txLen, 8).eq(0),
            self.txBlock.word_select(self.txLen+1, 8).eq(0),
            self.txLen.eq(self.txLen + 2),
            self.dbgif.command.eq( CMD_RESET ),
            self.dbgif.go.eq(1)
        ]
        m.next='DAP_Wait_Done'
    # ----------------------------------------------------------------------------------
    def RESP_SWJ_Pins_Setup(self, m):
        # <b:0x10> <b:PinOutput> <b:PinSelect> <w:PinWait>
        # Control and monitor SWJ/JTAG pins
        m.d.sync += [
            self.dbgif.pinsin.eq( self.rxBlock.bit_select(8,16) ),
            self.dbgif.dwrite.eq( self.rxBlock.bit_select(24,32) ),
            self.dbgif.command.eq( CMD_PINS_WRITE ),
            self.dbgif.go.eq(1)
            ]
        m.next = 'DAP_SWJ_Pins_PROCESS';

    def RESP_SWJ_Pins_Process(self, m):
        # Spin waiting for debug interface to do its thing
        with m.If((self.dbgif.go==1) & (self.dbg_done==0)):
            m.d.sync+=self.dbgif.go.eq(0)
        with m.If((self.dbgif.go==0) & (self.dbg_done==1)):
            m.d.sync+=[
                self.txBlock.word_select(self.txLen, 8).eq(self.dbgif.pinsout),
                self.txLen.eq(self.txLen + 1)
            ]
            m.next='COMPLETE_COMMAND'

    # ----------------------------------------------------------------------------------
    def RESP_SWJ_Clock(self, m):
        # <0x11> <w:newclock>
        # Set clock frequency for JTAG and SWD comms
        m.d.sync += [
            self.dbgif.dwrite.eq( self.rxBlock.bit_select(8,32) ),
            self.dbgif.command.eq( CMD_SET_CLK ),
            self.dbgif.go.eq(1)
            ]
        m.next='DAP_Wait_Done'
    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    def RESP_SWJ_Sequence_Setup(self, m):
        # <b:0x12> <b:Count> [n x <bSeqDat>.....]
        # Generate SWJ Sequence data
        m.d.sync += [
            # Number of bits to be transferred
            self.transferSCount.eq(Mux(self.rxBlock.word_select(1,8),Cat(self.rxBlock.word_select(1,8),C(0,8)),C(256,16))),
            self.swj_txb.eq(0),

            # Setup to have control over swdo, swclk and swwr (set for output), with clocks of 1 clock cycle
            self.dbgif.dwrite.eq(0),
            self.dbgif.pinsin.eq(0b0000_0011_0001_0011),
            self.swjbcount.eq(0),
            self.dbgif.command.eq(CMD_PINS_WRITE)
            ]
        m.next = 'DAP_SWJ_Sequence_PROCESS'

    def RESP_SWJ_Sequence_Process(self, m):
        with m.Switch(self.swj_txb):
            # Grab next octet(s) from stream ------------------------------------------------------------
            with m.Case(0):
                with m.If(self.streamOut.valid & self.streamOut.ready):
                    m.d.sync += [
                        self.tfrData.eq(self.streamOut.payload),
                        self.swj_txb.eq(1)
                    ]
                with m.Else():
                    # If we're showing ~valid then this packet is foreshortened
                    with m.If(~self.streamOut.valid):
                        m.next = 'Error'
                    with m.Else():
                        m.d.sync += self.busy.eq(0)

            # Write the data bit -----------------------------------------------------------------------
            with m.Case(1):
                m.d.sync += [
                    self.dbgif.pinsin[1].eq(self.tfrData.bit_select(0,1)),
                    self.dbgif.pinsin[12].eq(1),
                    self.dbgif.pinsin[0].eq(0),
                    self.tfrData.eq(Cat(C(1,0),self.tfrData[1:8])),
                    self.transferSCount.eq(self.transferSCount-1),
                    self.dbgif.go.eq(1),
                    self.swjbcount.eq(self.swjbcount+1),
                    self.swj_txb.eq(2)
                ]

            # Wait for bit to be accepted, then we can drop clk ----------------------------------------
            with m.Case(2):
                with m.If(self.dbg_done==0):
                    m.d.sync += self.dbgif.go.eq(0)
                with m.If ((self.dbgif.go==0) & (self.dbg_done==1)):
                    m.d.sync += [
                        self.dbgif.pinsin[0].eq(1),
                        self.dbgif.go.eq(1),
                        self.swj_txb.eq(3)
                        ]

            # Now wait for clock to be complete, and move to next bit ----------------------------------
            with m.Case(3):
                with m.If(self.dbg_done==0):
                    m.d.sync += self.dbgif.go.eq(0)
                with m.If ((self.dbgif.go==0) & (self.dbg_done==1)):
                    with m.If(self.transferSCount!=0):
                        m.d.sync += self.swj_txb.eq(Mux(self.swjbcount,1,0))
                    with m.Else():
                        m.next = 'COMPLETE_COMMAND'

    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    def RESP_SWD_Configure(self, m):
        # <0x13> <ConfigByte>
        # Setup configuration for SWD
        m.d.sync += [
            self.dbgif.dwrite.eq( self.rxBlock.word_select(1,8) ),
            self.dbgif.command.eq( CMD_SET_SWD_CFG ),
            self.dbgif.go.eq(1)
            ]
        m.next='DAP_Wait_Done'
    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    # SWO Commands
    # ============
    def RESP_SWO_Transport(self, m):
        # <b:0x17> <b:Transport>
        # Set SWO transport mode
        # Transport: 0=None, 1=DAP_SWO_Data command, 2=WinUSB endpoint (not supported)
        transport = self.rxBlock.word_select(1,8)

        # Only transport modes 0 (None) and 1 (Data command) are supported
        # Mode 2 (WinUSB streaming) requires separate endpoint which we don't implement
        with m.If((transport == SWO_TRANSPORT_NONE) | (transport == SWO_TRANSPORT_DATA)):
            m.d.sync += [
                self.txBlock.word_select(self.txLen, 8).eq(0),  # Status OK
                self.txLen.eq(self.txLen + 1)
            ]
        with m.Else():
            # Unsupported transport mode
            m.d.sync += [
                self.txBlock.word_select(self.txLen, 8).eq(0xff),
                self.txLen.eq(self.txLen + 1)
            ]

        m.next = 'RESPOND'
    # ----------------------------------------------------------------------------------
    def RESP_SWO_Mode(self, m):
        # <b:0x18> <b:Mode>
        # Set SWO capture mode
        # Mode: 0=Off, 1=UART, 2=Manchester
        mode = self.rxBlock.word_select(1,8)

        with m.If((mode == SWO_MODE_OFF) | (mode == SWO_MODE_UART) | (mode == SWO_MODE_MANCHESTER)):
            m.d.sync += [
                self.swoMode.eq(mode),
                self.txBlock.word_select(self.txLen, 8).eq(0),  # Status OK
                self.txLen.eq(self.txLen + 1)
            ]
            # Update the output mode signal for the trace core
            # Map CMSIS-DAP SWO modes to trace core input formats:
            # SWO_MODE_OFF (0) -> 0x00 (disabled)
            # SWO_MODE_UART (1) -> 0x12 (NRZ asynchronous ITM)
            # SWO_MODE_MANCHESTER (2) -> 0x10 (Manchester asynchronous ITM)
            with m.If(mode == SWO_MODE_OFF):
                m.d.sync += self.swo_mode_out.eq(0x00)
            with m.Elif(mode == SWO_MODE_UART):
                m.d.sync += self.swo_mode_out.eq(0x12)  # NRZ async ITM
            with m.Elif(mode == SWO_MODE_MANCHESTER):
                m.d.sync += self.swo_mode_out.eq(0x10)  # Manchester async ITM
            m.d.comb += self.swo_mode_strobe.eq(1)
        with m.Else():
            # Unsupported mode
            m.d.sync += [
                self.txBlock.word_select(self.txLen, 8).eq(0xff),
                self.txLen.eq(self.txLen + 1)
            ]

        m.next = 'RESPOND'
    # ----------------------------------------------------------------------------------
    def RESP_SWO_Baudrate(self, m):
        # <b:0x19> <w:Baudrate>
        # Set SWO baudrate
        # Request contains 4-byte baudrate, response returns actual configured baudrate
        requested_baudrate = self.rxBlock.bit_select(8,32)

        # Store the requested baudrate (we accept any baudrate, actual accuracy depends on hardware)
        m.d.sync += [
            self.swoBaudrate.eq(requested_baudrate),
            self.swo_baudrate_out.eq(requested_baudrate),
            # Return the baudrate we configured (same as requested)
            self.txBlock.bit_select(self.txLen*8, 32).eq(requested_baudrate),
            self.txLen.eq(self.txLen + 4),
        ]
        m.d.comb += self.swo_baudrate_strobe.eq(1)

        m.next = 'RESPOND'
    # ----------------------------------------------------------------------------------
    def RESP_SWO_Control(self, m):
        # <b:0x1A> <b:Control>
        # Control SWO capture
        # Control: 0=Stop, 1=Start
        control = self.rxBlock.word_select(1,8)

        with m.If(control == 0):
            # Stop capture
            m.d.sync += [
                self.swoActive.eq(0),
                self.txBlock.word_select(self.txLen, 8).eq(0),  # Status OK
                self.txLen.eq(self.txLen + 1)
            ]
        with m.Elif(control == 1):
            # Start capture - only if mode is configured
            with m.If(self.swoMode != SWO_MODE_OFF):
                m.d.sync += [
                    self.swoActive.eq(1),
                    self.swoOverrun.eq(0),  # Clear overrun on start
                    self.txBlock.word_select(self.txLen, 8).eq(0),  # Status OK
                    self.txLen.eq(self.txLen + 1)
                ]
            with m.Else():
                # Can't start if mode is off
                m.d.sync += [
                    self.txBlock.word_select(self.txLen, 8).eq(0xff),
                    self.txLen.eq(self.txLen + 1)
                ]
        with m.Else():
            # Invalid control value
            m.d.sync += [
                self.txBlock.word_select(self.txLen, 8).eq(0xff),
                self.txLen.eq(self.txLen + 1)
            ]

        m.next = 'RESPOND'
    # ----------------------------------------------------------------------------------
    def RESP_SWO_Status(self, m):
        # <b:0x1B>
        # Get SWO status
        # Response: <b:TraceStatus> <w:TraceCount>
        # TraceStatus bits:
        #   Bit 0: Trace Capture active
        #   Bit 6: Trace Stream error
        #   Bit 7: Trace Buffer Overrun

        # Build status byte
        status = Signal(8)
        m.d.comb += status.eq(Cat(
            self.swoActive,           # Bit 0: Capture active
            C(0, 5),                  # Bits 1-5: Reserved
            C(0, 1),                  # Bit 6: Stream error (not tracked)
            self.swoOverrun,          # Bit 7: Buffer overrun
        ))

        m.d.sync += [
            self.txBlock.word_select(self.txLen, 8).eq(status),
            # Trace count - we report 0 since actual data goes via trace endpoint
            # In a full implementation, this would report bytes available in buffer
            self.txBlock.bit_select((self.txLen+1)*8, 32).eq(0),
            self.txLen.eq(self.txLen + 5),
        ]

        m.next = 'COMPLETE_COMMAND'
    # ----------------------------------------------------------------------------------
    def RESP_SWO_ExtendedStatus(self, m):
        # <b:0x1E> <b:Request>
        # Get extended SWO status
        # Request bits determine what to return:
        #   Bit 0: Return Trace Status
        #   Bit 1: Return Trace Count
        #   Bit 2: Return Index/Timestamp
        request = self.rxBlock.word_select(1,8)

        # Build status byte
        status = Signal(8)
        m.d.comb += status.eq(Cat(
            self.swoActive,           # Bit 0: Capture active
            C(0, 5),                  # Bits 1-5: Reserved
            C(0, 1),                  # Bit 6: Stream error
            self.swoOverrun,          # Bit 7: Buffer overrun
        ))

        # Always include status
        m.d.sync += [
            self.txBlock.word_select(self.txLen, 8).eq(status),
            self.txLen.eq(self.txLen + 1)
        ]

        # If trace count requested (bit 1)
        with m.If(request.bit_select(1,1)):
            m.d.sync += [
                self.txBlock.bit_select(self.txLen*8, 32).eq(0),  # Trace count = 0
                self.txLen.eq(self.txLen + 4),
            ]

        # If timestamp requested (bit 2) - add after count
        with m.If(request.bit_select(2,1)):
            m.d.sync += [
                self.txBlock.bit_select(self.txLen*8, 32).eq(0),  # Timestamp = 0
                self.txLen.eq(self.txLen + 4),
            ]

        # If both requested (bit 0 and 1) - add 0 for now as dummy
        with m.If(request.bit_select(0,2) == 3):
            m.d.sync += [
                self.txBlock.bit_select((self.txLen+1)*8, 16).eq(0),
                self.txLen.eq(self.txLen + 3),
            ]

        m.next = 'COMPLETE_COMMAND'
    # ----------------------------------------------------------------------------------
    def RESP_SWO_Data(self, m):
        # <b:0x1C> <s:Count>
        # Read SWO trace data
        # Request: 2-byte max count to read
        # Response: <b:TraceStatus> <s:TraceCount> [<b:TraceData>...]
        #
        # Note: In ORBTrace, actual SWO data is streamed via the dedicated trace USB
        # endpoint, not through this command. This command returns status but no data.
        # This is compliant with the spec - we just report 0 bytes available.

        # Build status byte
        status = Signal(8)
        m.d.comb += status.eq(Cat(
            self.swoActive,           # Bit 0: Capture active
            C(0, 5),                  # Bits 1-5: Reserved
            C(0, 1),                  # Bit 6: Stream error
            self.swoOverrun,          # Bit 7: Buffer overrun
        ))

        m.d.sync += [
            self.txBlock.word_select(self.txLen, 8).eq(status),
            # Return 0 bytes of trace data (actual data goes via trace endpoint)
            self.txBlock.bit_select((self.txLen+1)*8, 16).eq(0),
            self.txLen.eq(self.txLen + 3),
        ]

        m.next = 'COMPLETE_COMMAND'
    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    # Atomic Commands (DAP_ExecuteCommands and DAP_QueueCommands)
    # ===========================================================
    def RESP_ExecuteCommands_Setup(self, m):
        # <b:0x7F> <b:NumCmd> [Command Requests...]
        # Execute multiple DAP commands from a single packet
        # NumCmd is the number of commands to execute
        # Command Requests are concatenated command data

        m.d.sync += [
            self.execNumCmd.eq(self.rxBlock.word_select(1,8)),
            self.execCmdCount.eq(0),
            self.execState.eq(0),
            self.execFromQueue.eq(0),
            # Initialize response with command ID and NumCmd placeholder
            self.txBlock.word_select(0,8).eq(C(DAP_ExecuteCommands,8)),
            self.txBlock.word_select(1,8).eq(0),  # Will be updated with actual count
            self.txLen.eq(2),
            self.txedLen.eq(0),
        ]
        m.next = 'DAP_ExecuteCommands_PROCESS'

    def RESP_QueueCommands_Setup(self, m):
        # <b:0x7E> <b:NumCmd> [Command Requests...]
        # Queue multiple DAP commands for later execution
        # Commands are queued until a non-queue command is received

        # If this is the first queue packet, initialize the queue
        with m.If(~self.queueActive):
            m.d.sync += [
                self.queueActive.eq(1),
                self.queueWrPtr.eq(0),
                self.queueRdPtr.eq(0),
                self.respWrPtr.eq(0),
                self.respRdPtr.eq(0),
                self.queuePackets.eq(0),
                self.execState.eq(40),  # Wait for queueWrPtr to take effect
            ]
        with m.Else():
            m.d.sync += self.execState.eq(0)

        # Explicitly read NumCmd from stream
        m.d.sync += self.busy.eq(0)
        with m.If(self.streamOut.valid & self.streamOut.ready):
            m.d.sync += [
                self.execNumCmd.eq(self.streamOut.payload),
                self.execCmdCount.eq(0),
                # Initialize response with <0x7E> <0x00> (OK)
                self.txBlock.word_select(0, 8).eq(DAP_QueueCommands),
                self.txBlock.word_select(1, 8).eq(0),
                self.txLen.eq(2),
                self.execState.eq(0),
                self.busy.eq(1) # Stop stream to prevent overrun in State 0
            ]
            m.next = 'DAP_QueueCommands_STORE'

    def RESP_QueueCommands_Store(self, m):
        # Store incoming command data into the queue RAM
        # State machine:
        # 0: Store command byte count for this packet, then store commands
        # 1: Store command bytes from stream
        # 2: Packet complete, return to IDLE

        with m.Switch(self.execState):
            # Wait for queueWrPtr initialization (first queue packet only)
            with m.Case(40):
                # queueWrPtr is now stable at 0, proceed to store NumCmd
                m.d.sync += [
                    self.execState.eq(0),
                    self.busy.eq(0), # Ensure we can receive data
                ]

            # Store the NumCmd at the start of this packet's data in queue
            with m.Case(0):
                m.d.sync += [
                    self.queueram.adr.eq(self.queueWrPtr),
                    self.queueram.dat_w.eq(self.execNumCmd),
                    self.queueram.we.eq(1),
                    self.queueWrPtr.eq(self.queueWrPtr + 1),  # Increment after storing NumCmd
                    self.execState.eq(1),
                    self.busy.eq(0), # Ensure we can receive data
                ]

            # Store command bytes from stream
            with m.Case(1):
                m.d.sync += [
                    self.queueram.we.eq(0),
                    self.busy.eq(0),
                ]

                with m.If(self.streamOut.valid & self.streamOut.ready):
                    m.d.sync += [
                        self.queueram.adr.eq(self.queueWrPtr),
                        self.queueram.dat_w.eq(self.streamOut.payload),
                        self.queueram.we.eq(1),
                        self.queueWrPtr.eq(self.queueWrPtr + 1),
                    ]

                    # Check if this is the last byte of the packet
                    with m.If(self.streamOut.last):
                        m.d.sync += [
                            self.queueWrPtr.eq(self.queueWrPtr + 1),
                            self.queuePackets.eq(self.queuePackets + 1),
                            self.execState.eq(2),
                        ]
                with m.Else():
                    with m.If(~self.streamOut.valid):
                        # Packet ended unexpectedly
                        m.d.sync += [
                            self.queueWrPtr.eq(self.queueWrPtr + 1),
                            self.queuePackets.eq(self.queuePackets + 1),
                            self.execState.eq(2),
                        ]
                    with m.Else():
                        m.d.sync += self.busy.eq(0)

            # Packet stored, return to COMPLETE_COMMAND to send acknowledgement
            with m.Case(2):
                m.d.sync += self.queueram.we.eq(0)
                m.next = 'COMPLETE_COMMAND'

    def RESP_ExecuteQueuedCommands_Setup(self, m):
        # Called when a non-queue command is received while queue is active
        # First execute all queued commands, then execute the triggering command

        m.d.sync += [
            self.execState.eq(0),
            self.execFromQueue.eq(1),
            self.respWrPtr.eq(0),
            self.respRdPtr.eq(0),
            self.queueRdPtr.eq(0),  # Reset queue read pointer to start from beginning
            # Save the current command that triggered execution
            self.savedRxBlock.eq(self.rxBlock),
            self.savedRxLen.eq(self.rxLen),
            self.savedRxedLen.eq(self.rxedLen),
        ]
        m.next = 'DAP_ExecuteQueued_PROCESS'

    def RESP_ExecuteQueued_Process(self, m):
        # Process queued commands packet by packet
        # State machine:
        # 0: Read NumCmd from queue for current packet
        # 1: Wait for RAM read
        # 2: Process commands in current packet
        # 3: Read command byte from queue
        # 4: Wait for RAM read, dispatch command
        # 5: Wait for command completion
        # 6: Store response byte to response RAM
        # 7: Move to next command or packet
        # 8: All queued packets done, send responses
        # 9: Send response packets
        # 10: Execute the triggering command

        with m.Switch(self.execState):
            # Read NumCmd for current packet - set address
            with m.Case(0):
                m.d.sync += self.respram.we.eq(0)
                with m.If(self.queuePackets > 0):
                    m.d.sync += [
                        self.queueram.adr.eq(self.queueRdPtr),
                        self.execState.eq(20),  # Wait for RAM read
                    ]
                with m.Else():
                    # No more queued packets, send responses then execute trigger command
                    m.d.sync += self.execState.eq(10)

            # Wait for RAM read of NumCmd
            with m.Case(20):
                m.d.sync += self.execState.eq(1)

            # Now read NumCmd from dat_r (data is ready)
            with m.Case(1):
                m.d.sync += [
                    self.execNumCmd.eq(self.queueram.dat_r),
                    self.execCmdCount.eq(0),
                    self.queueRdPtr.eq(self.queueRdPtr + 1),
                    # Initialize response packet in RAM
                    self.respPktStart.eq(self.respWrPtr),
                    self.respram.adr.eq(self.respWrPtr),
                    self.respram.dat_w.eq(DAP_ExecuteCommands),
                    self.respram.we.eq(1),
                    self.execState.eq(2),
                ]

            # Store NumCmd placeholder
            with m.Case(2):
                m.d.sync += [
                    self.respram.adr.eq(self.respWrPtr + 1),
                    self.respram.dat_w.eq(0),
                    self.respram.we.eq(1),
                    self.respWrPtr.eq(self.respWrPtr + 2),
                    self.respPktCmdCnt.eq(0),
                    self.execState.eq(3),
                ]

            # Read command from queue
            with m.Case(3):
                m.d.sync += [
                    self.respram.we.eq(0),
                    self.txedLen.eq(0), # Initialize for later copying
                ]
                with m.If(self.execCmdCount < self.execNumCmd):
                    m.d.sync += [
                        self.queueram.adr.eq(self.queueRdPtr),
                        self.execState.eq(32), # Wait for RAM read
                    ]
                with m.Else():
                    # Update NumCmd in response packet
                    m.d.sync += [
                        self.respram.adr.eq(self.respPktStart + 1),
                        self.respram.dat_w.eq(self.respPktCmdCnt),
                        self.respram.we.eq(1),
                        self.queuePackets.eq(self.queuePackets - 1),
                        self.execState.eq(0),
                    ]

            # Wait for RAM read (Command Byte)
            with m.Case(32):
                m.d.sync += self.execState.eq(4)

            # Wait for RAM read, then determine arguments
            with m.Case(4):
                m.d.sync += [
                    self.rxBlock.word_select(0, 8).eq(self.queueram.dat_r),
                    self.queueRdPtr.eq(self.queueRdPtr + 1),
                    self.rxedLen.eq(1),
                    self.execState.eq(5),
                ]

            # Determine arguments (same logic as ExecuteCommands)
            with m.Case(5):
                m.d.sync += self.respram.we.eq(0)
                # Parse NumArgs based on command
                with m.Switch(self.rxBlock.word_select(0, 8)):
                     with m.Case(DAP_Disconnect, DAP_ResetTarget, DAP_SWO_Status, DAP_TransferAbort):
                         m.d.sync += [ self.rxLen.eq(1), self.execState.eq(7) ]
                     with m.Case(DAP_Info, DAP_Connect, DAP_SWD_Configure, DAP_SWO_Transport,
                                 DAP_SWO_Mode, DAP_SWO_Control, DAP_SWO_ExtendedStatus):
                         m.d.sync += [ self.rxLen.eq(2), self.execState.eq(6) ]
                     with m.Case(DAP_HostStatus, DAP_SWO_Data, DAP_Delay):
                         m.d.sync += [ self.rxLen.eq(3), self.execState.eq(6) ]
                     with m.Case(DAP_SWO_Baudrate, DAP_SWJ_Clock):
                         m.d.sync += [ self.rxLen.eq(5), self.execState.eq(6) ]
                     with m.Case(DAP_WriteABORT, DAP_TransferConfigure):
                         m.d.sync += [ self.rxLen.eq(6), self.execState.eq(6) ]
                     with m.Case(DAP_SWJ_Pins):
                         m.d.sync += [ self.rxLen.eq(7), self.execState.eq(6) ]
                     with m.Default():
                         # Error: unsupported command in queue. Just skip it.
                         m.d.sync += self.execState.eq(3)

            # Collect arguments from RAM
            with m.Case(6):
                with m.If(self.rxedLen < self.rxLen):
                    m.d.sync += [
                        self.queueram.adr.eq(self.queueRdPtr),
                        self.rxedLen.eq(self.rxedLen + 1), # Will be correct after read
                        self.execState.eq(33) # Wait for RAM read
                    ]
                with m.Else():
                    m.d.sync += self.execState.eq(7)

            # Wait for RAM read (Argument Byte)
            with m.Case(33):
                m.d.sync += self.execState.eq(30)

            # State 30: Wait for RAM read of argument
            with m.Case(30):
                m.d.sync += [
                    self.rxBlock.word_select((self.rxedLen - 1).as_unsigned(), 8).eq(self.queueram.dat_r),
                    self.queueRdPtr.eq(self.queueRdPtr + 1),
                    self.execState.eq(6)
                ]

            # Execute command - setup phase
            with m.Case(7):
                m.d.sync += [
                    self.dispatcher_return.eq(2),
                    self.execFromQueue.eq(1),
                    # Echo command byte to txBlock for common handler behavior
                    self.txBlock.word_select(0, 8).eq(self.rxBlock.word_select(0, 8)),
                    self.txLen.eq(1),
                    self.execState.eq(8)
                ]

            # Execute command - dispatch phase (txLen is now updated)
            with m.Case(8):
                m.next = 'Dispatch'

            # Returning from COMPLETE_COMMAND for Queued
            with m.Case(31):
                # Copy txBlock [0..txLen] to respram
                with m.If(self.txedLen < self.txLen):
                    m.d.sync += [
                        self.respram.adr.eq(self.respWrPtr),
                        self.respram.dat_w.eq(self.txBlock.word_select(self.txedLen, 8)),
                        self.respram.we.eq(1),
                        self.respWrPtr.eq(self.respWrPtr + 1),
                        self.txedLen.eq(self.txedLen + 1)
                    ]
                with m.Else():
                    m.d.sync += [
                        self.respram.we.eq(0),
                        self.respPktCmdCnt.eq(self.respPktCmdCnt + 1),
                        self.execCmdCount.eq(self.execCmdCount + 1),
                        self.execState.eq(3)
                    ]

            # All processed, send responses
            with m.Case(10):
                m.d.sync += [
                    self.respram.we.eq(0),
                    self.respram.adr.eq(0),
                    self.respRdPtr.eq(0),
                    self.execState.eq(11)
                ]

            # Wait for first RAM read (adr=0 set in case 10)
            with m.Case(11):
                # dat_r now contains mem[0], prefetch address 1
                m.d.sync += [
                    self.respram.adr.eq(1),
                    self.execState.eq(12)
                ]

            # Transmit response bytes
            with m.Case(12):
                with m.If(self.respRdPtr < self.respWrPtr):
                    # dat_r contains mem[respRdPtr] (prefetched last cycle)
                    m.d.sync += [
                        self.streamIn.payload.eq(self.respram.dat_r),
                        self.streamIn.valid.eq(1),
                        self.streamIn.last.eq(self.isV2 & (self.respRdPtr == self.respWrPtr - 1)),
                    ]
                    
                    with m.If(self.streamIn.ready & self.streamIn.valid):
                        m.d.sync += [
                            self.respRdPtr.eq(self.respRdPtr + 1),
                            # Prefetch next byte
                            self.respram.adr.eq(self.respRdPtr + 2),
                            self.streamIn.valid.eq(0)
                        ]
                with m.Else():
                    # All done, restore saved state and execute trigger command
                    m.d.sync += [
                        self.streamIn.valid.eq(0),
                        self.rxBlock.eq(self.savedRxBlock),
                        self.rxLen.eq(self.savedRxLen),
                        self.rxedLen.eq(self.savedRxedLen),
                        self.queueActive.eq(0),
                        self.execFromQueue.eq(0),
                        self.dispatcher_return.eq(0)
                    ]
                    m.next = 'Dispatch'

    def RESP_ExecuteCommands_Process(self, m):
        # Execute commands from a single packet (DAP_ExecuteCommands)
        # This processes commands inline from the stream
        #
        # The response format is: <0x7F> <NumCmd> <Response1> <Response2> ...
        # Each response is the concatenated output from each command.
        #
        # State machine:
        # 0: Get command byte from stream
        # 1: Determine command parameters needed
        # 2: Collect parameters
        # 3: Execute command and append response to txBlock
        # 4: Move to next command or finish

        with m.Switch(self.execState):
            # Check for more commands
            with m.Case(0):
                with m.If(self.execCmdCount >= self.execNumCmd):
                    m.d.sync += [
                        self.txBlock.word_select(1, 8).eq(self.execCmdCount),
                        self.dispatcher_return.eq(0)
                    ]
                    m.next = 'COMPLETE_COMMAND'
                with m.Elif(self.streamOut.valid & self.streamOut.ready):
                    m.d.sync += [
                        self.rxBlock.word_select(0, 8).eq(self.streamOut.payload),
                        self.rxedLen.eq(1),
                        self.execState.eq(1)
                    ]
                with m.Else():
                    with m.If(~self.streamOut.valid):
                        m.d.sync += self.txBlock.word_select(1,8).eq(self.execCmdCount)
                        m.next = 'COMPLETE_COMMAND'
                    with m.Else():
                        m.d.sync += self.busy.eq(0)

            # Determine arguments
            with m.Case(1):
                # Parse NumArgs based on command
                with m.Switch(self.rxBlock.word_select(0, 8)):
                     with m.Case(DAP_Disconnect, DAP_ResetTarget, DAP_SWO_Status, DAP_TransferAbort):
                         m.d.sync += [ self.rxLen.eq(1), self.execState.eq(3) ]
                     with m.Case(DAP_Info, DAP_Connect, DAP_SWD_Configure, DAP_SWO_Transport,
                                 DAP_SWO_Mode, DAP_SWO_Control, DAP_SWO_ExtendedStatus):
                         m.d.sync += [ self.rxLen.eq(2), self.execState.eq(2) ]
                     with m.Case(DAP_HostStatus, DAP_SWO_Data, DAP_Delay):
                         m.d.sync += [ self.rxLen.eq(3), self.execState.eq(2) ]
                     with m.Case(DAP_SWO_Baudrate, DAP_SWJ_Clock):
                         m.d.sync += [ self.rxLen.eq(5), self.execState.eq(2) ]
                     with m.Case(DAP_WriteABORT, DAP_TransferConfigure):
                         m.d.sync += [ self.rxLen.eq(6), self.execState.eq(2) ]
                     with m.Case(DAP_SWJ_Pins):
                         m.d.sync += [ self.rxLen.eq(7), self.execState.eq(2) ]
                     with m.Default():
                         # Error: unsupported command. Return 0xFF.
                         m.d.sync += [
                             self.txBlock.word_select(self.txLen, 8).eq(self.rxBlock.word_select(0, 8)),
                             self.txBlock.word_select(self.txLen+1, 8).eq(0xFF),
                             self.txLen.eq(self.txLen + 2),
                             self.execCmdCount.eq(self.execCmdCount + 1),
                             self.execState.eq(0)
                         ]

            # Collect arguments from stream
            with m.Case(2):
                with m.If(self.rxedLen < self.rxLen):
                    with m.If(self.streamOut.valid & self.streamOut.ready):
                        m.d.sync += [
                            self.rxBlock.word_select(self.rxedLen, 8).eq(self.streamOut.payload),
                            self.rxedLen.eq(self.rxedLen + 1)
                        ]
                    with m.Else():
                        m.d.sync += self.busy.eq(0)
                with m.Else():
                    m.d.sync += self.execState.eq(3)

            # Execute command
            with m.Case(3):
                m.d.sync += [
                    self.dispatcher_return.eq(1),
                    self.execFromQueue.eq(0),
                    # Echo command byte
                    self.txBlock.word_select(self.txLen, 8).eq(self.rxBlock.word_select(0, 8)),
                    self.txLen.eq(self.txLen + 1)
                ]
                m.next = 'Dispatch'

    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    def RESP_JTAG_Configure_Setup(self, m):
        # <b:0x15> <b:Count> n x [ <b:IRLength> ]
        # Set IR Length for Chain

        m.d.sync += [
            self.dbgif.command.eq( CMD_SET_JTAG_CFG ),
            self.jtag_ircount.eq(0),
            self.dbgif.dev.eq(self.rxBlock.bit_select(8,4)-1)
            ]
        m.next='JTAG_Configure_PROCESS';

    def RESP_JTAG_Configure_Process(self, m):
        # Collect octets representing the irlength for each member of the chain
        with m.If(self.streamOut.valid & self.streamOut.ready):
            m.d.sync += [
                self.dbgif.dwrite.bit_select( self.jtag_ircount,5 ).eq(self.streamOut.payload.bit_select(0,5)),
                self.jtag_ircount.eq(self.jtag_ircount+5)
            ]
            with m.If(self.streamOut.last):
                m.d.sync += self.dbgif.go.eq(1)
                m.next = 'DAP_Wait_Done'
        with m.Else():
            # If we're showing ~valid then this packet is foreshortened
            with m.If(~self.streamOut.valid):
                m.next = 'Error'
            with m.Else():
                m.d.sync += self.busy.eq(0)

    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    def RESP_JTAG_IDCODE_Setup(self, m):
        # <b:0x16> <b:JTAGIndex>
        # Request ID code for specified device
        m.d.sync += [
            self.dbgif.command.eq(CMD_JTAG_GET_ID),
            self.dbgif.dwrite.eq( self.rxBlock.bit_select(8,8) ),
            self.txLen.eq(6),
            self.txBlock.bit_select(16,32).eq(0),
            self.dbgif.go.eq(1)
            ]

        m.next = 'JTAG_IDCODE_Process'

    def RESP_JTAG_IDCODE_Process(self, m):
        with m.If(self.dbg_done==0):
            m.d.sync += self.dbgif.go.eq(0)
        with m.Elif(self.dbg_done==1):
            m.d.sync += [
                self.txBlock.bit_select(self.txLen*8, 32).eq(self.dbgif.dread),
                self.txLen.eq(self.txLen + 4)
            ]
            m.next = "COMPLETE_COMMAND"

    # ----------------------------------------------------------------------------------
    def RESP_TransferConfigure(self, m):
        # <b:0x04> <b:IdleCycles> <s:WaitRetry> <s:MatchRetry>
        # Configure transfer parameters
        m.d.sync += [
            self.waitRetry.eq(self.rxBlock.bit_select(16,16)),
            self.matchRetry.eq(self.rxBlock.bit_select(32,16)),

            # Send idleCycles to layers below
            self.dbgif.dwrite.eq(self.rxBlock.bit_select(8,8)),
            self.dbgif.command.eq(CMD_SET_TFR_CFG),
            self.dbgif.go.eq(1)
        ]

        m.next = 'DAP_Wait_Done'
    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    def RESP_Transfer_Setup(self, m):
        # <0x05> <b:DapIndex> <b:TfrCount] n x [ <b:TfrReq> <opt w:TfrData>]
        # Triggered at start of a Transfer data sequence
        # We have the command, index and transfer count, need to set up to get the transfers

        m.d.sync += [
            self.dbgif.dev.eq(self.rxBlock.bit_select(8,3)),
            self.transferTCount.eq(self.rxBlock.bit_select(16,8)),
            self.tfrram.adr.eq(0),
            self.tfr_txb.eq(0),
            self.readAgain.eq(0),
            self.readDelay.eq(0),
            self.readIgnore.eq(0),

            # Ensure any subsequent block read starts from scratch
            self.readBDelay.eq(0)
        ]

        # Filter for case someone tries to send us no transfers to perform
        # in which case we send back a good ack!
        with m.If(self.rxBlock.bit_select(16,8)!=0):
            m.next = 'DAP_Transfer_PROCESS'
        with m.Else():
            m.d.sync += [
                self.txBlock.word_select(self.txLen, 8).eq(1),
                self.txLen.eq(self.txLen + 1)
                ]
            m.next = 'COMPLETE_COMMAND'


    def RESP_Transfer_Process(self, m):
        m.d.comb += self.tfrram.dat_w.eq(self.dbgif.dread)

        with m.Switch(self.tfr_txb):
            # Get transfer request from stream, or the previous one if the post is finishing ----------
            with m.Case(0):
                m.d.sync += [
                    self.retries.eq(self.waitRetry),
                    self.matchretries.eq(self.matchRetry)
                    ]
                with m.If(self.readAgain):
                    m.d.sync += [
                        self.readAgain.eq(0),
                        # Use the old payload we got
                        self.tfrReq.eq(self.PendPayload),
                        self.tfr_txb.eq(1)
                    ]
                with m.Elif(self.transferTCount==0):
                    # No more transfers to be performed. If there's a posted transfer in progress then
                    # deal with that, otherwise go to post the reply
                    with m.If(self.readDelay):
                        # This is an end-of-post, so we need to do a read from RDBUFF
                        m.d.sync += [
                            self.tfr_txb.eq(6),
                            self.tfrReq.eq(0x0e),
                            self.readDelay.eq(0),
                        ]
                    with m.Else():
                        # Otherwise progress to the exit states
                        m.d.sync += self.tfr_txb.eq(10)

                with m.Else():
                    with m.If(~(self.streamOut.valid & self.streamOut.ready)):
                        # If we're showing ~valid then this packet is foreshortened
                        with m.If(~self.streamOut.valid):
                            m.next = 'Error'
                        with m.Else():
                            m.d.sync += self.busy.eq(0)
                    with m.Else():
                        # We are consuming this event, so count it
                        m.d.sync += self.transferTCount.eq(self.transferTCount-1)
                        # This is a good transaction from the stream, so record the fact it's in flow
                        m.d.sync += self.txBlock.word_select(1,8).eq(self.txBlock.word_select(1,8)+1)

                        # Check to see if readDelay continues...
                        # Rule for JTAG is any read, for SWD it's any AP read
                        # If it doesn't then we need to collect these data before progressing
                        with m.If(self.readDelay &
                                   ((self.isJTAG & (~self.streamOut.payload.bit_select(1,1))) |
                                    (~self.isJTAG & (self.streamOut.payload.bit_select(0,2)!=3)))):
                            m.d.sync += [
                                self.tfr_txb.eq(6),
                                self.tfrReq.eq(0x0e),
                                self.readDelay.eq(0),
                                self.readAgain.eq(1),
                                self.PendPayload.eq(self.streamOut.payload),
                                ]
                        with m.Else():
                            m.d.sync += [
                                self.tfrReq.eq(self.streamOut.payload),
                                self.tfr_txb.eq(1)
                            ]

            with m.Case(1):
                # Calculate if this is the start of readDelay
                m.d.sync += [
                    self.readDelay.eq((self.isJTAG & (self.tfrReq.bit_select(1,1))) |
                                    ((~self.isJTAG) & (self.tfrReq.bit_select(0,2)==3))),
                    self.readIgnore.eq((~self.readDelay) & ((self.isJTAG & (self.tfrReq.bit_select(1,1))) |
                                                          ((~self.isJTAG) & (self.tfrReq.bit_select(0,2)==3))))
                    ]

                # ..and now go do the read or write as appropriate
                with m.If ((~self.tfrReq.bit_select(1,1)) |
                           self.tfrReq.bit_select(4,1) |
                           self.tfrReq.bit_select(5,1) ):
                    # Need to collect the value
                    m.d.sync += self.tfr_txb.eq(2)
                with m.Else():
                    # It's a read, no value to collect
                    m.d.sync += self.tfr_txb.eq(6)

            # Collect the 32 bit transfer Data to go with the command ----------------------------
            with m.Case(2,3,4,5):
                with m.If(self.streamOut.valid & self.streamOut.ready):
                    m.d.sync+=[
                        # Beware, state used to select byte in word construction
                        self.tfrData.word_select((self.tfr_txb.bit_select(0,3)-2).as_unsigned(),8).eq(self.streamOut.payload),
                        self.tfr_txb.eq(self.tfr_txb+1)
                    ]

                    with m.If(self.tfrReq.bit_select(5,1) & (self.tfr_txb==6)):
                        # This is a match register write
                        m.d.sync += [
                            self.mask.eq(Cat(self.streamOut.payload,self.tfrData.bit_select(0,24))),
                            self.tfr_txb.eq(0)
                        ]
                with m.Else():
                    # If we're showing ~valid then this packet is foreshortened
                    with m.If(~self.streamOut.valid):
                        m.next = 'Error'
                    with m.Else():
                        m.d.sync +=self.busy.eq(0)

            # We have the command and any needed data, action it ---------------------------------------
            with m.Case(6):
                m.d.sync += [
                    self.dbgif.command.eq(CMD_TRANSACT),
                    self.dbgif.apndp.eq(self.tfrReq.bit_select(0,1)),
                    self.dbgif.rnw.eq(self.tfrReq.bit_select(1,1)),
                    self.dbgif.addr32.eq(self.tfrReq.bit_select(2,2)),
                    self.dbgif.dwrite.eq(self.tfrData),
                    self.dbgif.go.eq(1),
                    self.tfr_txb.eq(7),
                ]

            with m.Case(7): # We sent a command, wait for it to start being executed -----------------------------------
                with m.If(self.dbg_done==0):
                    m.d.sync+=[
                        self.dbgif.go.eq(0),
                        self.tfr_txb.eq(8)
                    ]

            # Wait for command to complete -------------------------------------------------------------
            with m.Case(8):
                with m.If(self.dbg_done==1):
                    # Write return value from this command into return frame
                    m.d.sync += self.txBlock.word_select(self.txLen, 8).eq(Cat(self.dbgif.ack,self.dbgif.perr,C(0,4))),
                    self.txLen.eq(self.txLen + 1),

                    # Now lets figure out how to handle this response....
                    # If we're to retry, then lets do it
                    with m.If(self.dbgif.ack==ACK_WAIT):
                        m.d.sync += [
                            self.retries.eq(self.retries-1),
                            self.tfr_txb.eq(Mux(self.retries!=0,6,10))
                        ]

                    # If we got a bad ACK then give up
                    with m.Elif((self.dbgif.ack!=ACK_OK) | (self.dbgif.perr)):
                        m.d.sync += self.tfr_txb.eq(10)

                    # Otherwise this one should be processed
                    with m.Else():
                        m.d.sync += self.tfr_txb.eq(9)

            # Good data reception, decide how to handle it -----------------------------------------------
            with m.Case(9):
                with m.If(self.tfrReq.bit_select(4,1)):
                    # This is a transfer match request
                    m.d.sync += self.matchretries.eq(self.matchretries-1)
                    with m.If(((self.dbgif.dread & self.mask) !=self.tfrData) & (self.matchretries==0)):
                        # Not a match and we've run out of attempts, so set bit 4
                        m.d.sync += self.txBlock.bit_select(21,1).eq(1)
                        m.d.sync += self.tfr_txb.eq(10)
                    with m.Else():
                        m.d.sync += self.tfr_txb.eq(6)

                with m.Else():
                    m.d.sync += self.readIgnore.eq(0)
                    with m.If((~self.readIgnore) & self.dbgif.rnw):
                        # We're instructed to record this...increment ram position
                        m.d.sync += self.tfrram.adr.eq(self.tfrram.adr+1)

                    m.d.sync += self.tfr_txb.eq(0)

            # Transfer completed, start sending data back -----------------------------------------
            with m.Case(10):
                m.d.sync += [
                    self.txb.eq(0),
                    self.txedLen.eq((self.tfrram.adr*4)+3)  # Record length of data to be returned
                ]
                m.next = 'UPLOAD_RXED_DATA'

    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------
    def RESP_TransferBlock_Setup(self, m):
        # <B:0x06> <B:DapIndex> <S:TransferCount> <B:TransferReq> n x [ <W:TransferData> ])
        # Triggered at start of a TransferBlock data sequence
        # We have the command, index and transfer count, need to set up to get the transfers
        # Note that a posted read can stretch over multiple calls to this handler, so we have
        # to be careful to maintain posted status, (and reset it when any other call is done).

        m.d.sync += [
            # DAP Index is 1 byte in, transfer count is dealt with at the end
            self.dbgif.dev.eq(self.rxBlock.bit_select(8,3)),
            self.tfrram.adr.eq(0),

            # We will not read back the first word immediately if we're in JTAG read
            # or SWD read of the AP
            self.readBDelay.eq((self.isJTAG & self.rxBlock.bit_select(33,1)) |
                              ((~self.isJTAG) & (self.rxBlock.bit_select(32,2)==3))),

            # We only delay the first read if we weren't already in delay mode
            self.readBIgnore.eq((~self.readBDelay) &
                                ((self.isJTAG & self.rxBlock.bit_select(33,1)) |
                                 ((~self.isJTAG) & (self.rxBlock.bit_select(32,2)==3)))),

            self.dbgif.command.eq(CMD_TRANSACT),

            # Transfer Req is 4 bytes in
            self.dbgif.apndp.eq(self.rxBlock.bit_select(32,1)),
            self.dbgif.rnw.eq(self.rxBlock.bit_select(33,1)),
            self.dbgif.addr32.eq(self.rxBlock.bit_select(34,2)),

            # Reset the number of responses sent back
            self.txBlock.bit_select(8,16).eq(C(0,16)),
            self.Bretries.eq(self.waitRetry),

            # Decide which state to jump to depending on if we have data to collect
            self.tfB_txb.eq(Mux(self.rxBlock.bit_select(33,1),4,0))
        ]

        # Filter for case someone tries to send us no transfers to perform
        # in which case we send back a good ack!
        with m.If(self.rxBlock.bit_select(16,16)!=0):
            m.d.sync += self.transferBCount.eq(self.rxBlock.bit_select(16,16)-1)
            m.next = 'DAP_TransferBlock_PROCESS'
        with m.Else():
            m.d.sync += [
                self.txBlock.word_select(self.txLen, 8).eq(1),
                self.txLen.eq(self.txLen + 1)
            ]
            m.next = 'COMPLETE_COMMAND'

    def RESP_TransferBlock_Process(self, m):
        m.d.comb += self.tfrram.dat_w.eq(self.dbgif.dread)

        with m.Switch(self.tfB_txb):

            # Collect the 32 bit transfer Data to go with the command ----------------------------------
            with m.Case(0,1,2,3):
                with m.If(self.streamOut.ready & self.streamOut.valid):
                    m.d.sync+=[
                        self.dbgif.dwrite.word_select(self.tfB_txb,8).eq(self.streamOut.payload),
                        self.tfB_txb.eq(self.tfB_txb+1),
                    ]
                with m.Else():
                    # If we're showing ~valid then this packet is foreshortened
                    with m.If(~self.streamOut.valid):
                        m.next = 'Error'
                    with m.Else():
                        m.d.sync +=self.busy.eq(0)

            # We have the command and any needed data, action it ---------------------------------------
            with m.Case(4):
                m.d.sync += [
                    self.dbgif.go.eq(1),
                    self.Bretries.eq(self.Bretries-1),
                    self.tfB_txb.eq(5)
                ]

            # Wait for command to be accepted ----------------------------------------------------------
            with m.Case(5):
                with m.If(~self.dbg_done):
                    m.d.sync += [
                        self.dbgif.go.eq(0),
                        self.tfB_txb.eq(6)
                        ]

            # We sent a command, wait for it to start being executed -----------------------------------
            with m.Case(6):
                with m.If(self.dbg_done==1):
                    # Write return value from this command into return frame
                    m.d.sync += [
                        self.txBlock.word_select(self.txLen, 8).eq(Cat(self.dbgif.ack,self.dbgif.perr,C(0,4))),
                        self.txLen.eq(self.txLen + 1)
                    ]

                    # Now lets figure out how to handle this response
                    # If we're to retry, then let's do it
                    with m.If(self.dbgif.ack==ACK_WAIT):
                        m.d.sync += self.tfB_txb.eq(Mux(self.Bretries!=0,4,8))

                    # If we got a bad ACK then give up
                    with m.Elif((self.dbgif.ack!=ACK_OK) | (self.dbgif.perr)):
                        m.d.sync += self.tfB_txb.eq(8)

                    with m.Else():
                        m.d.sync += self.readBIgnore.eq(0)
                        with m.If(~self.readBIgnore):
                            m.d.sync += self.transferBCount.eq(self.transferBCount-1)
                            m.d.sync += self.txBlock.bit_select(8,16).eq(self.txBlock.bit_select(8,16)+1)

                            # If this is something that resulted in data, then store the data
                            with m.If(self.dbgif.rnw):
                                m.d.sync += self.tfrram.adr.eq(self.tfrram.adr+1)

                        # Keep going if appropriate
                        with m.If((self.transferBCount!=0) | self.readBIgnore):
                            m.d.sync += [
                                self.Bretries.eq(self.waitRetry),
                                self.tfB_txb.eq(Mux(self.dbgif.rnw,4,0))
                            ]

                        with m.Else():
                            m.d.sync += self.tfB_txb.eq(8)

            # Transfer completed, start sending data back ---------------------------------------
            with m.Case(8,9,10,11):
                with m.If(self.streamIn.ready):
                    m.d.sync += [
                        # Beware, we use the bottom two bits of the state to select the byte to return
                        self.streamIn.payload.eq(self.txBlock.word_select(self.tfB_txb.bit_select(0,2),8)),
                        self.streamIn.valid.eq(1),
                        self.tfB_txb.eq(self.tfB_txb+1),
                        # End of transfer if there are no data to return
                        self.streamIn.last.eq(self.isV2 & ((self.tfB_txb==11) | ((self.dbgif.rnw==0) & (self.tfB_txb==8))))
                    ]

            # Initial data sent, decide what to do next ----------------------------------------------
            with m.Case(12):
                m.d.sync += [
                    self.txb.eq(0),
                    self.txedLen.eq((self.tfrram.adr*4)+4)  # Record length of data that will be returned
                ]
                m.next = 'UPLOAD_RXED_DATA'

    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------

    def RESP_Transfer_Complete(self, m):
        # Complete the process of returning data collected via either Transfer_Process or
        # TransferBlock_Process. Data count to be transferred is inferred by ram address and
        # the payload is in the tfrram.

        with m.Switch(self.txb):
            # Prepare transfer ------------------------------------------------------------------------
            with m.Case(0):
                m.d.sync += [
                    self.transferCCount.eq(self.tfrram.adr),
                    self.tfrram.adr.eq(0),
                ]

                with m.If(self.tfrram.adr!=0):
                    m.d.sync += self.txb.eq(1)
                with m.Else():
                    m.d.sync += self.txb.eq(7)

            # Wait for ram to propagate through -------------------------------------------------------
            with m.Case(1):
                m.d.sync += self.txb.eq(2)

            # Collect transfer value from RAM store ---------------------------------------------------
            with m.Case(2):
                m.d.sync += [
                    self.transferCCount.eq(self.transferCCount-1),
                    self.streamIn.payload.eq(self.tfrram.dat_r.word_select(0,8)),
                    self.txb.eq(3)
                ]

            # Send 32 bit value to outgoing stream -------------------------------------------
            with m.Case(3,4,5,6):
                m.d.sync += self.streamIn.valid.eq(1)
                with m.If(self.streamIn.ready & self.streamIn.valid):
                    m.d.sync += [
                        self.txb.eq(self.txb+1),
                        self.streamIn.payload.eq(self.tfrram.dat_r.word_select((self.txb-2).as_unsigned(),8)),
                        # 5 because of pipeline
                        self.streamIn.last.eq(self.isV2 & (~self.transferCCount.bool()) & (self.txb==5)),
                        self.streamIn.valid.eq(self.txb!=6)
                    ]

            # Finished this send ---------------------------------------------------------------------
            with m.Case(7):
                with m.If(self.streamIn.ready):
                    with m.If(~self.transferCCount.bool()):
                        with (m.If(self.isV2)):
                            m.next = 'COMPLETE_COMMAND'
                        with m.Else():
                            m.next = 'V1PACKETFILL'
                    with m.Else():
                        m.d.sync += [
                            self.txb.eq(1),
                            self.tfrram.adr.eq(self.tfrram.adr+1)
                        ]

    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------

    def RESP_Sequence_Setup(self, m):
        # <0x1D or 0x14> <SequenceCount> <SequenceInfo> ...
        # Generate SWD sequence and output on SWDIO or capture from SWDIO
        # or generate JTAG sequence on TCK, TMS, TDI with optional capture of TDO

        # Collect how many sequences we'll be processing, then move to get the first one
        m.d.sync += [
            self.seqCount.eq(self.rxBlock.word_select(1,8)),

            # Use the timing from the layer below
            self.dbgif.dwrite.eq(0),

            # In case this is CMSIS-DAP v1, keep a tally of whats been sent so we can pad the packet
            self.txedLen.eq(2),

            # For SWO we control swclk, swdio, swwr direction is set by request
            # For JTAG we control tms, tck, tdi, swwr set to output
            self.dbgif.pinsin.eq(Mux(self.isJTAG,0b0001_0111_0001_0001 , 0b0001_0011_0000_0001)),
            self.dbgif.command.eq(CMD_PINS_WRITE),
            self.seq_txb.eq(0)
        ]
        m.next = 'DAP_Sequence_PROCESS'

    def RESP_Sequence_PROCESS(self,m):
        m.d.sync += self.streamIn.valid.eq(0)

        with m.Switch(self.seq_txb):

            # -------------- # Send frontmatter
            with m.Case(0):
                with m.If(self.streamIn.ready):
                    m.d.sync += [
                        # Send frontmatter for reponse
                        self.streamIn.payload.eq(Mux(self.isJTAG,DAP_JTAG_Sequence,DAP_SWD_Sequence)),
                        self.streamIn.last.eq(0),
                        self.streamIn.valid.eq(1),

                        # This is the 'OK' that will be sent out next
                        self.seqPendingTX.eq(0),

                        # If there's nothing to be done then we are finished, otherwise start
                        self.seq_txb.eq(Mux(self.seqCount!=0,1,7))
                    ]

            # -------------- Next sequence, so Get info for it
            with m.Case(1):
                with m.If(self.streamOut.ready & self.streamOut.valid):
                    m.d.sync += [
                        self.seqCount.eq(self.seqCount-1),
                        self.seqckCycles.eq(self.streamOut.payload.bit_select(0,6)),

                        # If we're reading then we don't want to write to SWD, we do if it's JTAG (TMS)
                        self.dbgif.pinsin[4].eq(Mux(self.isJTAG,1,~self.streamOut.payload[7])),
                        self.seqIn.eq(0),

                        # Decide on correct state to move to and setup output for read or write condition
                        self.seqIsRead.eq(self.streamOut.payload[7]),
                        self.seq_txb.eq(Mux(self.isJTAG,2,Mux(self.streamOut.payload[7],3,2)))
                    ]
                    # If this is a JTAG sequence then set TMS
                    with m.If(self.isJTAG):
                        m.d.sync += self.dbgif.pinsin.bit_select(1,1).eq(self.streamOut.payload[6])
                with m.Else():
                    # If we're showing ~valid then this packet is foreshortened
                    with m.If(~self.streamOut.valid):
                        m.next = 'Error'
                    with m.Else():
                        m.d.sync += self.busy.eq(0)

            # -------------- We are writing SWO, or JTAG, so get byte of output data
            with m.Case(2):
                with m.If(self.streamOut.ready & self.streamOut.valid):
                    m.d.sync += [
                        self.seqOut.eq(self.streamOut.payload),
                        self.bitCount.eq(0),
                        self.seq_txb.eq(3)
                    ]
                with m.Else():
                    # If we're showing ~valid then this packet is foreshortened
                    with m.If(~self.streamOut.valid):
                        m.next = 'Error'
                    with m.Else():
                        m.d.sync += self.busy.eq(0)

            # -------------- Now output or input these data
            with m.Case(3):
                m.d.sync += [
                    # Send clock low
                    self.dbgif.pinsin.bit_select(0,1).eq(0),

                    self.seqckCycles.eq(self.seqckCycles-1),
                    self.dbgif.go.eq(1),
                    self.seq_txb.eq(4),
                    # Write to TDI if JTAG, SWDIO if SWD
                    self.dbgif.pinsin.bit_select(Mux(self.isJTAG,2,1),1).eq(self.seqOut.bit_select(self.bitCount,1))
                ]

            # ------------- Waiting until we can set TCK/SWCLK->1
            with m.Case(4):
                with m.If(self.dbg_done==0):
                    m.d.sync += self.dbgif.go.eq(0)
                with m.If ((self.dbgif.go==0) & (self.dbg_done==1)):
                    m.d.sync += [
                        # Bit is established, change the clock
                        self.dbgif.pinsin.bit_select(0,1).eq(1),
                        self.dbgif.go.eq(1),
                        self.seq_txb.eq(5)
                    ]

            # ------------- Sent this bit, waiting for clock 1 to complete
            with m.Case(5):
                with m.If(self.dbg_done==0):
                    m.d.sync += self.dbgif.go.eq(0)
                with m.If ((self.dbgif.go==0) & (self.dbg_done==1)):
                    m.d.sync += [
                        # Read from SWDIO for SWD, TDO for JTAG
                        self.seqIn.bit_select(self.bitCount,1).eq(Mux(self.isJTAG,self.dbgif.pinsout.bit_select(3,1),self.dbgif.pinsout.bit_select(1,1))),
                        self.bitCount.eq(self.bitCount+1),
                        self.seq_txb.eq(6)
                        ]

            # ------------- ...if this capture is complete then send it back, then decide
            # ------------     if there is still work to be done
            with m.Case(6):
                with m.If((self.seqckCycles==0) | (self.bitCount==0)):
                    # Either this word is full or this sequence is finished
                    with m.If(self.streamIn.ready):
                        m.d.sync += self.bitCount.eq(0)
                        with m.If(self.seqckCycles!=0):
                            # This sequence isn't finished yet
                            m.d.sync += [
                                self.seqIn.eq(0),
                                self.seq_txb.eq(Mux(self.isJTAG,2,Mux(self.seqIsRead,3,2)))
                            ]
                        with m.Else():
                            # This sequence is finished, get the next one if there are any left to get
                            m.d.sync += self.seq_txb.eq(Mux(self.seqCount!=0,1,7))

                        with m.If(self.seqIsRead):
                            m.d.sync += [
                                self.streamIn.payload.eq(self.seqPendingTX),
                                self.streamIn.valid.eq(1),
                                self.seqPendingTX.eq(self.seqIn),
                                self.txedLen.eq(self.txedLen+1),
                            ]
                with m.Else():
                    # This isn't the last bit of this sequence, read or write the next
                    m.d.sync += self.seq_txb.eq(3)

            # ------------- Send the final byte, with last set
            with m.Case(7):
                with m.If(self.streamIn.ready):
                    m.d.sync += [
                        self.streamIn.payload.eq(self.seqPendingTX),
                        self.streamIn.last.eq(self.isV2),
                        self.streamIn.valid.eq(1),
                        self.seq_txb.eq(8)
                    ]

            # ------------- Now decide how to terminate
            with m.Case(8):
                    with m.If(self.isV2 | (self.txedLen==DAP_V1_MAX_PACKET_SIZE)):
                        m.next = 'IDLE'
                    with m.Else():
                        m.next = 'V1PACKETFILL'

    # ----------------------------------------------------------------------------------
    # ----------------------------------------------------------------------------------

    def elaborate(self,platform):
        done_cdc      = Signal(2)
        self.dbg_done = Signal()

        m = Module()
        # Reset everything before we start

        m.d.sync += self.streamIn.valid.eq(0)
        m.d.comb += self.streamOut.ready.eq(~self.busy)

        m.submodules.tfrram = self.tfrram = WideRam()

        # Command queue and response queue RAMs for atomic commands (only when enabled)
        if self.with_new_cmsis_dap:
            m.submodules.queueram = self.queueram = ByteRam(QUEUE_DEPTH)
            m.submodules.respram = self.respram = ByteRam(QUEUE_RESP_DEPTH)

        m.d.comb += self.dbgif.is_jtag.eq(self.isJTAG)

        # Organise the CDC from the debug interface
        m.d.sync += done_cdc.eq(Cat(done_cdc[1],self.dbgif.done))
        m.d.comb += self.dbg_done.eq(done_cdc==0b11)

        # Latch the read data at the rising edge of done signal
        m.d.comb += self.tfrram.we.eq(done_cdc==0b10)

        with m.FSM(domain="sync") as decoder:

    #########################################################################################

            # Collect packet type identifier
            # ------------------------------
            with m.State('IDLE'):
                m.d.sync += [
                    self.txedLen.eq(0),

                    # Reset dispatcher return to standard mode for new packets
                    self.dispatcher_return.eq(0),

                    # Default return is packet name followed by 0 (no error)
                    self.txBlock.word_select(0,16).eq(Cat(self.streamOut.payload,C(0,8))),
                    self.txLen.eq(1),

                    # Grab incoming from usb
                    self.rxedLen.eq(1),
                    self.rxBlock.word_select(0,8).eq(self.streamOut.payload),
                ]

                # Only process if this is the start of a packet (i.e. it's not overrrun or similar)
                with m.If(self.streamOut.valid & self.streamOut.ready & self.streamOut.first):
                    m.next = 'PacketSwitch'
                    m.d.sync += self.busy.eq(1)
                with m.Else():
                    m.d.sync += self.busy.eq(0)

    #########################################################################################

            # Have a packet type, decide how to handle it
            # -------------------------------------------
            with m.State('PacketSwitch'):

                with m.Switch(self.rxBlock.word_select(0,8)):
                    if_new_dap = lambda *cases: [m.Case(c) for c in cases] if self.with_new_cmsis_dap else []

                    with m.Case(DAP_Disconnect, DAP_ResetTarget, DAP_TransferAbort, DAP_SWO_Status):
                        m.d.sync+= self.rxLen.eq(1)
                        m.next='Dispatch'

                    with m.Case(DAP_Info, DAP_Connect, DAP_SWD_Configure, DAP_SWJ_Sequence,
                                DAP_JTAG_IDCODE, DAP_JTAG_Sequence, DAP_SWD_Sequence, DAP_JTAG_Configure,
                                DAP_SWO_Transport, DAP_SWO_Mode, DAP_SWO_Control, DAP_SWO_ExtendedStatus):
                        m.d.sync+=self.rxLen.eq(2)
                        m.d.sync += self.busy.eq(0)
                        m.next = 'RxParams'

                    with m.Case(DAP_HostStatus, DAP_Delay, DAP_Transfer, DAP_SWO_Data):
                        m.d.sync+=self.rxLen.eq(3)
                        m.d.sync += self.busy.eq(0)
                        m.next = 'RxParams'

                    with m.Case(DAP_SWJ_Clock, DAP_TransferBlock, DAP_SWO_Baudrate):
                        m.d.sync+=self.rxLen.eq(5)
                        m.d.sync += self.busy.eq(0)
                        m.next = 'RxParams'

                    with m.Case(DAP_WriteABORT, DAP_TransferConfigure):
                        m.d.sync+=self.rxLen.eq(6)
                        m.d.sync += self.busy.eq(0)
                        m.next = 'RxParams'

                    with m.Case(DAP_SWJ_Pins):
                        m.d.sync+=self.rxLen.eq(7)
                        m.d.sync += self.busy.eq(0)
                        m.next = 'RxParams'

                    if self.with_new_cmsis_dap:
                        with m.Case(DAP_ExecuteCommands):
                            # DAP_ExecuteCommands needs NumCmd (1 byte)
                            m.d.sync+=self.rxLen.eq(2)
                            m.d.sync += self.busy.eq(0)
                            m.next = 'RxParams'

                        with m.Case(DAP_QueueCommands):
                            # Handle QueueCommands directly to control stream consumption explicitly
                            m.next = 'RESP_QueueCommands_Setup'

                    with m.Default():
                        # Check if queue is active and this is a non-queue command
                        # If so, we need to execute queued commands first
                        if self.with_new_cmsis_dap:
                            with m.If(self.queueActive):
                                m.next = 'ExecuteQueuedFirst'
                            with m.Else():
                                m.next = 'Error'
                        else:
                            m.next = 'Error'

    #########################################################################################

            # Need to collect parameters to go with the command
            # -------------------------------------------------
            with m.State('RxParams'):
                # Grab next byte in this packet
                with m.If(self.streamOut.valid & self.streamOut.ready):
                    m.d.sync += [
                        self.rxBlock.word_select(self.rxedLen,8).eq(self.streamOut.payload),
                        self.rxedLen.eq(self.rxedLen+1)
                    ]

                    # Don't grab more data if we've got what we were commanded for
                    with m.If(self.rxedLen+1==self.rxLen):
                        m.next = 'Dispatch'
                        m.d.sync += self.busy.eq(1)

                with m.Else():
                    # If we're showing ~valid then this packet is foreshortened
                    with m.If(~self.streamOut.valid):
                        m.next = 'Error'
                    with m.Else():
                        # Otherwise request data
                        m.d.sync += self.busy.eq(0)

    #########################################################################################

            # Dispatch the command - we've got everything for this packet so let's process it
            # -------------------------------------------------------------------------------
            with m.State('Dispatch'):
                # Initialize response packet with the command byte
                # Also reset dispatcher_return to ensure standard commands route to RESPOND
                m.d.sync += [
                    self.txBlock.word_select(0, 8).eq(self.rxBlock.word_select(0, 8)),
                    self.txLen.eq(1),
                    self.txedLen.eq(0),
                    self.dispatcher_return.eq(0)
                ]
                
                # If queue is active and this is a standard command, execute queue first (only when enabled)
                if self.with_new_cmsis_dap:
                    with m.If((self.dispatcher_return == 0) & self.queueActive):
                        self.RESP_ExecuteQueuedCommands_Setup(m)
                    with m.Else():
                        with m.Switch(self.rxBlock.word_select(0,8)):

                            # General Commands
                            # ================
                            with m.Case(DAP_Info):
                                self.RESP_Info(m)

                            with m.Case(DAP_HostStatus):
                                self.RESP_HostStatus(m)

                            with m.Case(DAP_Connect):
                                self.RESP_Connect_Setup(m)

                            with m.Case(DAP_Disconnect):
                                self.RESP_Disconnect(m)

                            with m.Case(DAP_WriteABORT):
                                self.RESP_WriteABORT(m)

                            with m.Case(DAP_Delay):
                                self.RESP_Delay(m)

                            with m.Case(DAP_ResetTarget):
                                self.RESP_ResetTarget(m)

                            # SWO Commands (only when new features enabled)
                            # ============
                            with m.Case(DAP_SWO_Transport):
                                self.RESP_SWO_Transport(m)

                            with m.Case(DAP_SWO_Mode):
                                self.RESP_SWO_Mode(m)

                            with m.Case(DAP_SWO_Baudrate):
                                self.RESP_SWO_Baudrate(m)

                            with m.Case(DAP_SWO_Control):
                                self.RESP_SWO_Control(m)

                            with m.Case(DAP_SWO_Status):
                                self.RESP_SWO_Status(m)

                            with m.Case(DAP_SWO_ExtendedStatus):
                                self.RESP_SWO_ExtendedStatus(m)

                            with m.Case(DAP_SWO_Data):
                                self.RESP_SWO_Data(m)

                            # Common SWD/JTAG Commands
                            # ========================
                            with m.Case(DAP_SWJ_Pins):
                                self.RESP_SWJ_Pins_Setup(m)

                            with m.Case(DAP_SWJ_Clock):
                                self.RESP_SWJ_Clock(m)

                            with m.Case(DAP_SWJ_Sequence):
                                self.RESP_SWJ_Sequence_Setup(m)

                            # SWD Commands
                            # ============
                            with m.Case(DAP_SWD_Configure):
                                self.RESP_SWD_Configure(m)

                            with m.Case(DAP_SWD_Sequence):
                                self.RESP_Sequence_Setup(m)

                            # JTAG Commands
                            # =============
                            with m.Case(DAP_JTAG_Sequence):
                                self.RESP_Sequence_Setup(m)

                            with m.Case(DAP_JTAG_Configure):
                                self.RESP_JTAG_Configure_Setup(m)

                            with m.Case(DAP_JTAG_IDCODE):
                                self.RESP_JTAG_IDCODE_Setup(m)

                            # Transfer Commands
                            # =================
                            with m.Case(DAP_TransferConfigure):
                                self.RESP_TransferConfigure(m)

                            with m.Case(DAP_Transfer):
                                self.RESP_Transfer_Setup(m)

                            with m.Case(DAP_TransferBlock):
                                self.RESP_TransferBlock_Setup(m)

                            # Atomic Commands
                            # ===============
                            with m.Case(DAP_ExecuteCommands):
                                self.RESP_ExecuteCommands_Setup(m)

                            with m.Case(DAP_QueueCommands):
                                self.RESP_QueueCommands_Setup(m)

                            # AOB
                            # ===
                            with m.Default():
                                m.next = 'Error'
                else:
                    # When new features disabled, dispatch commands directly without queue check
                    with m.Switch(self.rxBlock.word_select(0,8)):

                        # General Commands
                        # ================
                        with m.Case(DAP_Info):
                            self.RESP_Info(m)

                        with m.Case(DAP_HostStatus):
                            self.RESP_HostStatus(m)

                        with m.Case(DAP_Connect):
                            self.RESP_Connect_Setup(m)

                        with m.Case(DAP_Disconnect):
                            self.RESP_Disconnect(m)

                        with m.Case(DAP_WriteABORT):
                            self.RESP_WriteABORT(m)

                        with m.Case(DAP_Delay):
                            self.RESP_Delay(m)

                        with m.Case(DAP_ResetTarget):
                            self.RESP_ResetTarget(m)

                        # Common SWD/JTAG Commands
                        # ========================
                        with m.Case(DAP_SWJ_Pins):
                            self.RESP_SWJ_Pins_Setup(m)

                        with m.Case(DAP_SWJ_Clock):
                            self.RESP_SWJ_Clock(m)

                        with m.Case(DAP_SWJ_Sequence):
                            self.RESP_SWJ_Sequence_Setup(m)

                        # SWD Commands
                        # ============
                        with m.Case(DAP_SWD_Configure):
                            self.RESP_SWD_Configure(m)

                        with m.Case(DAP_SWD_Sequence):
                            self.RESP_Sequence_Setup(m)

                        # JTAG Commands
                        # =============
                        with m.Case(DAP_JTAG_Sequence):
                            self.RESP_Sequence_Setup(m)

                        with m.Case(DAP_JTAG_Configure):
                            self.RESP_JTAG_Configure_Setup(m)

                        with m.Case(DAP_JTAG_IDCODE):
                            self.RESP_JTAG_IDCODE_Setup(m)

                        # Transfer Commands
                        # =================
                        with m.Case(DAP_TransferConfigure):
                            self.RESP_TransferConfigure(m)

                        with m.Case(DAP_Transfer):
                            self.RESP_Transfer_Setup(m)

                        with m.Case(DAP_TransferBlock):
                            self.RESP_TransferBlock_Setup(m)

                        # AOB (SWO and Atomic commands not supported in safe mode)
                        # ===
                        with m.Default():
                            m.next = 'Error'

    #########################################################################################

            # Cases for error conditions
            # --------------------------
            with m.State('Error'):
                self.RESP_Invalid(m)

    #########################################################################################

            # Cases for individual process handlers
            # -------------------------------------
            with m.State('DAP_SWJ_Pins_PROCESS'):
              self.RESP_SWJ_Pins_Process(m)

            with m.State('DAP_SWO_Data_PROCESS'):
              self.RESP_Not_Implemented(m)

            with m.State('DAP_SWJ_Sequence_PROCESS'):
                self.RESP_SWJ_Sequence_Process(m)

            with m.State('DAP_JTAG_Sequence_PROCESS'):
              self.RESP_Sequence_PROCESS(m)

            with m.State('DAP_Transfer_PROCESS'):
              self.RESP_Transfer_Process(m)

            with m.State('DAP_TransferBlock_PROCESS'):
              self.RESP_TransferBlock_Process(m)

            with m.State('DAP_Sequence_PROCESS'):
              self.RESP_Sequence_PROCESS(m)

            with m.State('UPLOAD_RXED_DATA'):
              self.RESP_Transfer_Complete(m)

            with m.State('JTAG_IDCODE_Process'):
              self.RESP_JTAG_IDCODE_Process(m)

            with m.State('JTAG_Configure_PROCESS'):
              self.RESP_JTAG_Configure_Process(m)

            with m.State('DAP_Wait_Done'):
                self.RESP_Wait_Done(m)

            with m.State('DAP_Wait_Connect_Done'):
                self.RESP_Wait_Connect_Done(m)

            # Atomic Command States (only when new features enabled)
            # =====================
            if self.with_new_cmsis_dap:
                with m.State('DAP_ExecuteCommands_PROCESS'):
                    self.RESP_ExecuteCommands_Process(m)

                with m.State('RESP_QueueCommands_Setup'):
                    self.RESP_QueueCommands_Setup(m)

                with m.State('DAP_QueueCommands_STORE'):
                    self.RESP_QueueCommands_Store(m)

                with m.State('DAP_ExecuteQueued_PROCESS'):
                    self.RESP_ExecuteQueued_Process(m)

                with m.State('ExecuteQueuedFirst'):
                    # When a non-queue command arrives while queue is active,
                    # we need to execute all queued commands first
                    self.RESP_ExecuteQueuedCommands_Setup(m)

    #########################################################################################

            with m.State('COMPLETE_COMMAND'):
                if self.with_new_cmsis_dap:
                    with m.Switch(self.dispatcher_return):
                        with m.Case(0): # Standard
                            m.next = 'RESPOND'
                        with m.Case(1): # ExecuteCommands
                            m.d.sync += [
                                self.execCmdCount.eq(self.execCmdCount + 1),
                                self.execState.eq(0)
                            ]
                            m.next = 'DAP_ExecuteCommands_PROCESS'
                        with m.Case(2): # ExecuteQueued
                            m.d.sync += [
                                self.txedLen.eq(0), # Start copying from txBlock
                                self.execState.eq(31) # Copy response state
                            ]
                            m.next = 'DAP_ExecuteQueued_PROCESS'
                        with m.Default():
                            m.next = 'IDLE'
                else:
                    # When new features disabled, just go to RESPOND
                    m.next = 'RESPOND'

            with m.State('RESPOND'):
                m.d.sync += [
                    self.streamIn.valid.eq(self.txedLen<self.txLen),
                    self.streamIn.payload.eq(self.txBlock.word_select(self.txedLen,8)),

                    # This is the end of the packet if we've filled the length and it's v2
                    self.streamIn.last.eq(self.isV2 & (self.txedLen==self.txLen-1))
                    ]

                with m.If(self.streamIn.ready & self.streamIn.valid):
                    m.d.sync += [
                        self.txedLen.eq(self.txedLen+1),
                        self.streamIn.valid.eq(0)
                    ]

                with m.If(self.txedLen==self.txLen):
                    with m.If(self.isV2 | (self.txedLen==DAP_V1_MAX_PACKET_SIZE)):
                        # Everything is transmitted, return to idle condition
                        m.next = 'IDLE'
                    with m.Else():
                        m.next = 'V1PACKETFILL'

            with m.State('V1PACKETFILL'):
                m.d.sync += [
                    self.streamIn.valid.eq(self.txedLen<DAP_V1_MAX_PACKET_SIZE),
                    self.streamIn.payload.eq(0),
                ]

                with m.If(self.streamIn.ready & self.streamIn.valid):
                    m.d.sync+=[
                        self.txedLen.eq(self.txedLen+1),
                        self.streamIn.valid.eq(0)
                        ]

                with m.If(self.txedLen==DAP_V1_MAX_PACKET_SIZE):
                    m.next = 'IDLE'


    #########################################################################################

        return m
