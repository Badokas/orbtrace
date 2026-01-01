from litex.build.generic_platform import *
from litex.build.lattice import LatticePlatform
from litex.build.openfpgaloader import OpenFPGALoader

from litex.soc.cores.bitbang import I2CMaster
from litex.soc.integration.soc import SoCRegion

from ..crg_ecp5 import CRG

from litespi.opcodes import SpiNorFlashOpCodes as Codes
from ..flash_modules import W25Q128JV # S25FL064L

from ..hyperram import HyperRAM

from ..serial_led import SerialLedController

from migen import ClockDomainsRenamer

# IOs ----------------------------------------------------------------------------------------------

_io = [
    # Clk / Rst
    ('clk30', 0, Pins('A8'), IOStandard('LVCMOS33')), # v9eng: solder 30mhz osc

    # Leds
    ('serial_led', 0, Pins('C6'), IOStandard('LVCMOS33')), # v9eng - was D6 on v9_1

    ('programn', 0, Pins('T13'), IOStandard('LVCMOS33')), # v9eng
    ('btn', 0, Pins('B7'), IOStandard('LVCMOS33'), Misc('PULLMODE=NONE')), # v9eng
    # ('btn_user', 0, Pins('B5'), IOStandard('LVCMOS33'), Misc('PULLMODE=NONE')), # v9eng

    ('userled1', 0, Pins('T15'), IOStandard('LVCMOS33')),
    ('userled2', 0, Pins('T14'), IOStandard('LVCMOS33')),

    # Debug
    ('debug', 0,
        Subsignal('jtck',     Pins('C9')),  # v9eng ok
        Subsignal('jtck_dir', Pins('D7')),  # v9eng ok
        Subsignal('jtms',     Pins('D8')),  # v9eng ok
        Subsignal('jtms_dir', Pins('C7')),  # v9eng ok
        Subsignal('jtdo',     Pins('C15')), # v9eng ok
        Subsignal('jtdi',     Pins('B16')), # v9eng ok
        Subsignal('jtdi_dir', Pins('C10')), # v9eng ok
        Subsignal('nrst',     Pins('D16')), # v9eng ok
        Subsignal('nrst_dir', Pins('C16')), # v9eng ok
        IOStandard('LVCMOS33')
    ),

    # Trace
    ('trace', 0,
        Subsignal('clk',  Pins('B13')), # v9eng
        Subsignal('data', Pins('A13 A14 B14 C14')), # v9eng
        IOStandard('LVCMOS33')
    ),

    # Target power
    ('target_power', 0,
        Subsignal('vtref_en',    Pins('P16')), # v9eng: dead pin
        Subsignal('vtref_sel',   Pins('L14')), # v9eng: dead pin
        Subsignal('vtref_fault', Pins('N16')), # v9eng: dead pin
        Subsignal('vtpwr_en',    Pins('C5')),  # v9eng
        Subsignal('vtpwr_sel',   Pins('M14')), # v9eng: dead pin
        Subsignal('vtpwr_fault', Pins('P15')), # v9eng : dead pin
        IOStandard('LVCMOS33')
    ),

    # GPIO
    ('gpio', 0,
        Subsignal('data', Pins('B8')), # v9eng ok
        Subsignal('dir',  Pins('A7')), # v9eng ok
    ),
    ('gpio', 1,
        Subsignal('data', Pins('D4')), # v9eng ok
        Subsignal('dir',  Pins('B9')), # v9eng ok
    ),
    ('gpio', 2,
        Subsignal('data', Pins('D9')), # v9eng ok
        Subsignal('dir',  Pins('E4')), # v9eng ok
    ),
    ('gpio', 3,
        Subsignal('data', Pins('C11')), # v9eng ok
        Subsignal('dir',  Pins('C13')), # v9eng ok
    ),
    ('gpio', 4,
        Subsignal('data', Pins('B11')), # v9eng ok
        Subsignal('dir',  Pins('C12')), # v9eng ok
    ),
    # ('gpio', 5,
    #     Subsignal('data', Pins('E4')), # v9eng: doesn't exist on trasos rev1
    #     Subsignal('dir',  Pins('B9')), # v9eng:  doesn't exist on trasos rev1
    # ),

    # HyperRAM
    ('hyperram', 0,
        Subsignal('rst_n',  Pins('C1')), # v9eng: ok
        Subsignal('cs_n', Pins('B2')),   # v9eng: ok
        Subsignal('clk',  Pins('C3')),   # v9eng: ok
        # Subsignal('clk_n',  Pins('D3')), # v9eng: not used atm
        Subsignal('rwds', Pins('D1')),   # v9eng: ok
        Subsignal('dq',   Pins('F2 B1 C2 E1 E3 E2 F3 G4')), # v9eng: ok
        IOStandard('LVCMOS33')
    ),

    # SPIFlash
    ('spiflash', 0,
        Subsignal('cs_n', Pins('N8')),
        Subsignal('mosi', Pins('T8')),
        Subsignal('miso', Pins('T7')),
        Subsignal('wp',   Pins('M7')),
        Subsignal('hold', Pins('N7')),
        IOStandard('LVCMOS33')
    ),
    ('spiflash4x', 0,
        Subsignal('cs_n', Pins('N8')),
        Subsignal('dq', Pins('T8', 'T7', 'M7', 'N7')),
        IOStandard('LVCMOS33')
    ),

    # USB
    ('ulpi', 0,
        Subsignal('rst_n',  Pins('T2')),
        Subsignal('clk_o',  Pins('T3')),
        Subsignal('dir',  Pins('P2')),
        Subsignal('nxt',  Pins('P1')),
        Subsignal('stp',  Pins('R2')),
        Subsignal('data', Pins('N1 M2 M1 L2 L1 K2 K1 K3')),
        IOStandard('LVCMOS33')
    ),

    # I2C
    ('i2c', 0,
        Subsignal('scl', Pins('D13')), # v9eng: ok
        Subsignal('sda', Pins('D11')), # v9eng: ok
        IOStandard('LVCMOS33')
    ),

    # TO BE DONE: UART RX B4 TX A4
    ("serial0", 0,
        Subsignal("rx", Pins("B4")),
        Subsignal("tx", Pins("A4")),
        IOStandard("LVCMOS33"),
        Misc('PULLMODE=UP')
    ),

]

# Connectors ---------------------------------------------------------------------------------------

_connectors = [
    ('ext',
        '- - - - - - - - - - - - - - - - - - '
        'J5 K1 J4 K2 - - '
        'K3 J1 J3 J2 - - '
        'H4 H2 H5 G1 - - '
        'G3 G2 H3 F1 - - '
        'G4 F2 G5 E1 - - '
        'F3 E2 E3 D1 - - '
        'F4 C1 F5 C2 - - '
        'D3 B1 C3 B2 - - '
        '- - - - '
    ),
]

# Platform -----------------------------------------------------------------------------------------

class Platform(LatticePlatform):
    default_clk_name   = 'clk30'
    default_clk_period = 1e9/30e6

    def __init__(self, device='25F', toolchain='trellis', **kwargs):
        assert device in ['25F', '45F']
        LatticePlatform.__init__(self, f'LFE5U-{device}-8BG256C', _io, _connectors, toolchain=toolchain, **kwargs)

    def get_crg(self, sys_clk_freq):
        crg = CRG(self, sys_clk_freq)
        crg.add_usb()
        return crg

    def get_flash_module(self):
        return W25Q128JV(Codes.READ_1_4_4)

    def usb_product(self, pid):
        return "TRASOS Bootloader" if pid == 0x3442 else "TRASOS Test" if pid == 0x0001 else "TRASOS"

    usb_manufacturer = "VOID9"
    usb_serial       = "N/A"
    usb_vid          = 0x1209
    usb_pid          = 0x3443

    def add_leds(self, soc):
        soc.submodules.serial_led = SerialLedController(self.request('serial_led'), 5)

        soc.led_status = soc.serial_led.leds[4]
        soc.led_debug  = soc.serial_led.leds[3]
        soc.led_trace  = soc.serial_led.leds[2]
        soc.led_vtref  = soc.serial_led.leds[1]
        soc.led_vtpwr  = soc.serial_led.leds[0]

    def add_platform_specific(self, soc):
        # I2C
        soc.submodules.i2c = I2CMaster(self.request('i2c'))

        # HyperRAM
        cdr = ClockDomainsRenamer({
            'hr':      'sys',
            'hr2x':    'sys2x',
            'hr_90':   'sys_90',
            'hr2x_90': 'sys2x_90',
        })

        pads = self.request('hyperram')

        soc.submodules.hyperram = cdr(HyperRAM(pads))
        soc.add_csr('hyperram')
        soc.bus.add_slave('hyperram', soc.hyperram.bus, SoCRegion(origin = soc.mem_map.get('hyperram', 0x20000000), size = 0x800000))

        soc.comb += pads.rst_n.eq(1)

    def create_programmer(self):
        return OpenFPGALoader('ecpix5')

    def do_finalize(self, fragment):
        LatticePlatform.do_finalize(self, fragment)
        self.add_period_constraint(self.lookup_request('clk30', loose=True), 1e9/30e6)
        #self.add_period_constraint(self.lookup_request('ulpi:clk', 0, loose=True), 1e9/60e6)
        self.add_period_constraint(self.lookup_request('trace:clk', 0, loose=True), 1e9/120e6)

    @classmethod
    def add_arguments(cls, parser):
        parser.add_argument('--device', choices = ['25F', '45F'], default = '25F', help = 'ECP5 device (default: 25F)')

    @classmethod
    def get_profile(cls, profile):
        return {
            'default': {
                'uart_name': 'stream',
                'with_debug': True,
                'with_trace': True,
                'with_target_power': True,
                'with_physical_uart': False,
                'with_new_cmsis_dap': False,
                #'with_dfu': 'runtime',
                'ecppack_bootaddr': '0x0',
                'ecppack_freq': 62.0,
                #'ecppack_spimode': 'qspi',
                'ecppack_compress': True,
            },
            'dfu': {
                'uart_name': 'stream',
                'with_debug': False,
                'with_trace': False,
                'with_physical_uart': False,
                'with_dfu': 'bootloader',
                'usb_pid': 0x3442,
                'led_default': 0xd, # status=purple
                'output_dir': 'build/trasos_dfu',
                'bootloader_auto_reset': True,
                'ecppack_bootaddr': '0x100000',
                'ecppack_freq': 62.0,
                #'ecppack_spimode': 'qspi',
                'ecppack_compress': True,
            },
            'test': {
                'uart_name': 'stream',
                'with_debug': False,
                'with_trace': False,
                'with_reset_csr': True,
                'with_test_io': True,
                'with_physical_uart': False,
                'with_dfu': 'bootloader',
                'usb_pid': 0x0001,
                'led_default': 0xe, # status=cyan
                'output_dir': 'build/trasos_test',
                'ecppack_compress': True,
            },
        }[profile]
