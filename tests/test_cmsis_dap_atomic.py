
import unittest

from amaranth import *
from amaranth.sim import Simulator, SimulatorContext
from luna.gateware.stream import StreamInterface
from orbtrace.debug.cmsis_dap import CMSIS_DAP
from sim_helpers import stream_put, stream_get, send_packet, recv_packet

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

        sim = Simulator(dut)
        sim.add_clock(1e-6)

        @sim.add_testbench
        async def bench(ctx: SimulatorContext):
            ctx.set(is_v2, 1)
            ctx.set(stream_in.ready, 1)
            await ctx.tick().repeat(10)

            packet = [0x7F, 0x02, 0x00, 0xF0, 0x01, 0x00, 0x00]
            for i, byte in enumerate(packet):
                await stream_put(ctx, stream_out, byte, first=(i==0), last=(i==len(packet)-1))

            response = []
            for _ in range(500):
                if ctx.get(stream_in.valid):
                    val = ctx.get(stream_in.payload)
                    last = ctx.get(stream_in.last)
                    response.append(val)
                    if last:
                        break
                await ctx.tick()
            
            self.assertEqual(len(response), 7)
            self.assertEqual(response[0], 0x7F)
            self.assertEqual(response[1], 0x02)

        sim.run()

    def test_queue_commands(self):
        stream_in = StreamInterface()
        stream_out = StreamInterface()
        dbgif = MockDBGIF()
        is_v2 = Signal()

        dut = CMSIS_DAP(stream_in, stream_out, dbgif, is_v2, with_new_cmsis_dap=True)

        sim = Simulator(dut)
        sim.add_clock(1e-6)

        @sim.add_testbench
        async def bench(ctx: SimulatorContext):
            ctx.set(is_v2, 1)
            ctx.set(stream_in.ready, 1)
            await ctx.tick().repeat(10)

            packet1 = [0x7E, 0x01, 0x00, 0xF0]
            for i, byte in enumerate(packet1):
                await stream_put(ctx, stream_out, byte, first=(i==0), last=(i==len(packet1)-1))

            response1 = []
            for _ in range(50):
                if ctx.get(stream_in.valid):
                    response1.append(ctx.get(stream_in.payload))
                    if ctx.get(stream_in.last): break
                await ctx.tick()
            self.assertEqual(response1, [0x7E, 0x00])
            
            await ctx.tick().repeat(10)

            packet2 = [0x00, 0xFE]
            for i, byte in enumerate(packet2):
                await stream_put(ctx, stream_out, byte, first=(i==0), last=(i==len(packet2)-1))

            response2 = []
            for _ in range(50):
                if ctx.get(stream_in.valid):
                    val = ctx.get(stream_in.payload)
                    last = ctx.get(stream_in.last)
                    response2.append(val)
                    if last: break
                await ctx.tick()
            
            self.assertTrue(len(response2) > 0)

        sim.run()

    def test_dap_info(self):
        stream_in = StreamInterface()
        stream_out = StreamInterface()
        dbgif = MockDBGIF()
        is_v2 = Signal()

        dut = CMSIS_DAP(stream_in, stream_out, dbgif, is_v2, with_new_cmsis_dap=True)

        sim = Simulator(dut)
        sim.add_clock(1e-6)

        @sim.add_testbench
        async def bench(ctx: SimulatorContext):
            ctx.set(is_v2, 1)
            ctx.set(stream_in.ready, 1)
            await ctx.tick().repeat(10)

            # 0x00: DAP_Info, 0xF0: Capabilities
            await send_packet(ctx, stream_out, [0x00, 0xF0])
            
            response = await recv_packet(ctx, stream_in)
            
            self.assertEqual(response[0], 0x00)
            self.assertEqual(response[1], 0x01) # Length
            self.assertEqual(response[2], 0x1F) # Capabilities (SWD, JTAG, SWO, Atomic)

        sim.run()

if __name__ == "__main__":
    unittest.main()
