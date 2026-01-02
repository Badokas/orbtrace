
from migen import *
from litex.soc.interconnect.stream import Endpoint, SyncFIFO
from litex.soc.cores.uart import RS232PHYTX, RS232PHYRX

class PhysicalUARTPHY(Module):
    def __init__(self, pads, clk_freq, baudrate=115200, tx_fifo_depth=16, rx_fifo_depth=16):
        self.sink = Endpoint([("data", 8)])
        self.source = Endpoint([("data", 8)])

        # Tuning words - separate for RX and TX to allow independent control if needed,
        # and to satisfy soc.py treating them as separate assignments.
        tuning_word = int((baudrate / clk_freq) * 2**32)
        
        # We manually instantiate RS232TX/RX with Signals for tuning_word
        self.tx_tuning_word = Signal(32, reset=tuning_word)
        self.rx_tuning_word = Signal(32, reset=tuning_word)

        # TX FIFO + PHY
        self.submodules.tx_fifo = tx_fifo = SyncFIFO([("data", 8)], tx_fifo_depth, buffered=True)
        self.submodules.tx = RS232PHYTX(pads, self.tx_tuning_word)
        self.comb += [
            self.sink.connect(tx_fifo.sink),
            tx_fifo.source.connect(self.tx.sink),
        ]

        # RX PHY + FIFO
        self.submodules.rx_fifo = rx_fifo = SyncFIFO([("data", 8)], rx_fifo_depth, buffered=True)
        self.submodules.rx = RS232PHYRX(pads, self.rx_tuning_word)
        self.comb += [
            self.rx.source.connect(rx_fifo.sink),
            rx_fifo.source.connect(self.source),
        ]
        
        # Monkey-patch tx and rx to expose tuning_word attribute so soc.py can access it
        self.tx.tuning_word = self.tx_tuning_word
        self.rx.tuning_word = self.rx_tuning_word
