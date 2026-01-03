import unittest
from migen import *
from orbtrace.physical_uart_phy import PhysicalUARTPHY
from litex.soc.interconnect.stream import SyncFIFO

class TestPhysicalUARTBuffering(unittest.TestCase):
    def test_fifo_presence(self):
        pads = Record([("tx", 1), ("rx", 1)])
        phy = PhysicalUARTPHY(pads, 100_000_000, 115200)
        
        # Verify FIFOs are present
        self.assertTrue(hasattr(phy, 'tx_fifo'), "TX FIFO not found")
        self.assertTrue(hasattr(phy, 'rx_fifo'), "RX FIFO not found")
        self.assertIsInstance(phy.tx_fifo, SyncFIFO, "TX FIFO is not a SyncFIFO")
        self.assertIsInstance(phy.rx_fifo, SyncFIFO, "RX FIFO is not a SyncFIFO")
        
        # Verify FIFO depths
        self.assertEqual(phy.tx_fifo.depth, 16)
        self.assertEqual(phy.rx_fifo.depth, 16)

    def test_custom_fifo_depth(self):
        pads = Record([("tx", 1), ("rx", 1)])
        phy = PhysicalUARTPHY(pads, 100_000_000, 115200, tx_fifo_depth=32, rx_fifo_depth=64)
        
        self.assertEqual(phy.tx_fifo.depth, 32)
        self.assertEqual(phy.rx_fifo.depth, 64)

if __name__ == "__main__":
    unittest.main()
