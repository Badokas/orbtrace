import unittest
from migen import *
from migen.fhdl.structure import _Statement
from orbtrace.physical_uart_phy import PhysicalUARTPHY

class TestPhysicalUARTPHY(unittest.TestCase):
    def test_phy_attributes(self):
        # Create mock pads
        pads = Record([("tx", 1), ("rx", 1)])
        
        # Instantiate PHY
        clk_freq = 100_000_000
        baudrate = 115200
        phy = PhysicalUARTPHY(pads, clk_freq, baudrate)
        
        # Verify TX attributes
        self.assertTrue(hasattr(phy.tx, 'tuning_word'), "PHY.tx should have tuning_word attribute")
        self.assertIsInstance(phy.tx.tuning_word, (Signal, Signal)), "tuning_word should be a Signal or equivalent"
        self.assertTrue(hasattr(phy.tx, 'sink'), "PHY.tx should have sink")
        
        # Verify RX attributes
        self.assertTrue(hasattr(phy.rx, 'tuning_word'), "PHY.rx should have tuning_word attribute")
        self.assertIsInstance(phy.rx.tuning_word, (Signal, Signal)), "tuning_word should be a Signal or equivalent"
        self.assertTrue(hasattr(phy.rx, 'source'), "PHY.rx should have source")
        
        # Verify calculation
        expected_tuning = int((baudrate / clk_freq) * (2**32))
        self.assertEqual(phy.tx_tuning_word.reset.value, expected_tuning)
        self.assertEqual(phy.rx_tuning_word.reset.value, expected_tuning)

    def test_phy_assignment(self):
        # Test that we can use .eq() on tuning_word
        pads = Record([("tx", 1), ("rx", 1)])
        phy = PhysicalUARTPHY(pads, 100_000_000, 115200)
        
        # soc.py logic check: can we assign a Signal to it?
        new_tuning = Signal(32)
        # This should not raise AttributeError
        assignment = phy.tx.tuning_word.eq(new_tuning)
        self.assertIsInstance(assignment, _Statement)

if __name__ == "__main__":
    unittest.main()
