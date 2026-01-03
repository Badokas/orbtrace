import asyncio
from amaranth import *
from amaranth.sim import Simulator, SimulatorContext

"""
Reproduction script for LUNA USBStreamOutEndpoint packet stitching behavior.

This script simulates the simplified logic of LUNA's USBStreamOutEndpoint to demonstrate
how consecutive full-sized packets (e.g., 64 bytes) are "stitched" into a single 
logical transfer, which suppresses the 'first' signal for subsequent packets.

Technical Context:
LUNA's USBStreamOutEndpoint tracks if a transfer is 'active'. If a packet is 
exactly the maximum packet size, it assumes the transfer might continue in the 
next packet and keeps 'transfer_active' high. The 'first' signal delivered
to the FIFO is calculated as (rx_first & ~transfer_active).

This behavior forces the CMSIS-DAP FSM to miss the 'first' pulse for any 
command packet that follows a 64-byte packet, leading to synchronization failure.
"""

class LUNALogic(Elaboratable):
    def __init__(self, max_packet_size):
        self.max_packet_size = max_packet_size
        
        # Inputs mimicking LUNA EndpointInterface
        self.rx_first = Signal()
        self.rx_last = Signal()
        self.write_en = Signal()
        
        # Internal state mimicking LUNA USBStreamOutEndpoint
        self.rx_cnt = Signal(range(max_packet_size + 1))
        self.transfer_active = Signal()
        
        # Output mimicking the signal written to the FIFO
        self.fifo_first = Signal()

    def elaborate(self, platform):
        m = Module()
        
        # full_packet is true if we've received max_packet_size bytes
        full_packet = (self.rx_cnt == self.max_packet_size - 1)
        
        # LUNA's logic for the 'first' bit in the FIFO:
        # It only pulses if 'rx_first' is high AND we aren't already in an active transfer.
        m.d.comb += self.fifo_first.eq(self.rx_first & ~self.transfer_active)
        
        with m.If(self.write_en):
            m.d.sync += self.rx_cnt.eq(self.rx_cnt + 1)
            
            # On the last byte of a packet, LUNA updates transfer_active
            with m.If(self.rx_last):
                m.d.sync += [
                    self.rx_cnt.eq(0),
                    self.transfer_active.eq(full_packet),
                ]
        
        return m

async def run_repro():
    # --- Scenario 1: max_packet_size = 64 (Original failure case) ---
    MAX_SIZE = 64
    dut = LUNALogic(MAX_SIZE)
    sim = Simulator(dut)
    sim.add_clock(1e-6)
    
    @sim.add_testbench
    async def bench(ctx: SimulatorContext):
        print(f"\n--- Simulating LUNA with max_packet_size = {MAX_SIZE} ---")
        
        # Packet 1: 64 bytes (Full size)
        print("Sending Packet 1 (64 bytes)...")
        for i in range(MAX_SIZE):
            ctx.set(dut.rx_first, 1 if i == 0 else 0)
            ctx.set(dut.rx_last, 1 if i == MAX_SIZE - 1 else 0)
            ctx.set(dut.write_en, 1)
            
            if i == 0:
                # First byte of Packet 1 should have fifo_first = 1
                await ctx.tick() 
                first_val = ctx.get(dut.fifo_first)
                print(f"  Packet 1, Byte 0: fifo_first = {first_val}")
                assert first_val == 1, "First packet should have fifo_first high"
            else:
                await ctx.tick()
        
        ctx.set(dut.write_en, 0)
        await ctx.tick()
        
        # Packet 2: 64 bytes (Full size)
        print("Sending Packet 2 (64 bytes)...")
        for i in range(MAX_SIZE):
            ctx.set(dut.rx_first, 1 if i == 0 else 0)
            ctx.set(dut.rx_last, 1 if i == MAX_SIZE - 1 else 0)
            ctx.set(dut.write_en, 1)
            
            if i == 0:
                # First byte of Packet 2 will have fifo_first = 0 
                # because transfer_active was set by Packet 1
                first_val = ctx.get(dut.fifo_first)
                print(f"  Packet 2, Byte 0: fifo_first = {first_val} <--- ISSUE REPRODUCED")
                assert first_val == 0, "Second 64-byte packet incorrectly has fifo_first low due to stitching"
                await ctx.tick()
            else:
                await ctx.tick()

        ctx.set(dut.write_en, 0)
        await ctx.tick()

    sim.run()

    # --- Scenario 2: max_packet_size = 65 (Workaround case) ---
    MAX_SIZE_FIX = 65
    dut_fix = LUNALogic(MAX_SIZE_FIX)
    sim_fix = Simulator(dut_fix)
    sim_fix.add_clock(1e-6)

    @sim_fix.add_testbench
    async def bench_fix(ctx: SimulatorContext):
        print(f"\n--- Simulating LUNA with max_packet_size = {MAX_SIZE_FIX} (Workaround) ---")
        
        # Packet 1: 64 bytes (Short packet relative to 65)
        print("Sending Packet 1 (64 bytes)...")
        for i in range(64):
            ctx.set(dut_fix.rx_first, 1 if i == 0 else 0)
            ctx.set(dut_fix.rx_last, 1 if i == 64 - 1 else 0)
            ctx.set(dut_fix.write_en, 1)
            
            if i == 0:
                await ctx.tick()
                first_val = ctx.get(dut_fix.fifo_first)
                print(f"  Packet 1, Byte 0: fifo_first = {first_val}")
                assert first_val == 1
            else:
                await ctx.tick()
        
        ctx.set(dut_fix.write_en, 0)
        await ctx.tick()
        
        # Packet 2: 64 bytes (Short packet relative to 65)
        print("Sending Packet 2 (64 bytes)...")
        for i in range(64):
            ctx.set(dut_fix.rx_first, 1 if i == 0 else 0)
            ctx.set(dut_fix.rx_last, 1 if i == 64 - 1 else 0)
            ctx.set(dut_fix.write_en, 1)
            
            if i == 0:
                # First byte of Packet 2 should now have fifo_first = 1
                # because Packet 1 was "short" and cleared transfer_active
                await ctx.tick()
                first_val = ctx.get(dut_fix.fifo_first)
                print(f"  Packet 2, Byte 0: fifo_first = {first_val} <--- FIXED")
                assert first_val == 1, "Workaround failed: Second 64-byte packet still has fifo_first low"
            else:
                await ctx.tick()

        ctx.set(dut_fix.write_en, 0)
        await ctx.tick()

    sim_fix.run()

if __name__ == "__main__":
    asyncio.run(run_repro())
