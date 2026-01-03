
import unittest
from amaranth import *
from amaranth.sim import Simulator, SimulatorContext
from luna.gateware.stream import StreamInterface
from orbtrace.debug.cmsis_dap import CMSIS_DAP
from sim_helpers import stream_put, stream_get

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

class TestCMSISDAPSwo(unittest.TestCase):
    def test_swo_commands(self):
        stream_in = StreamInterface()
        stream_out = StreamInterface()
        dbgif = MockDBGIF()
        is_v2 = Signal()

        dut = CMSIS_DAP(stream_in, stream_out, dbgif, is_v2, with_new_cmsis_dap=True)
        
        sim = Simulator(dut)
        sim.add_clock(1e-6)

        async def send_packet(ctx, packet):
            for i, byte in enumerate(packet):
                await stream_put(ctx, stream_out, byte, first=(i==0), last=(i==len(packet)-1))

        async def receive_response(ctx):
            response = []
            while True:
                if ctx.get(stream_in.valid):
                    val = ctx.get(stream_in.payload)
                    last = ctx.get(stream_in.last)
                    response.append(val)
                    if last:
                        break
                await ctx.tick()
            return response

        @sim.add_testbench
        async def bench(ctx: SimulatorContext):
            ctx.set(is_v2, 1)
            ctx.set(stream_in.ready, 1)
            await ctx.tick().repeat(10)

            # 1. DAP_SWO_Transport (0x17)
            await send_packet(ctx, [0x17, 0x01])
            resp = await receive_response(ctx)
            self.assertEqual(resp, [0x17, 0x00])

            # 2. DAP_SWO_Mode (0x18)
            await send_packet(ctx, [0x18, 0x01])
            resp = await receive_response(ctx)
            self.assertEqual(resp, [0x18, 0x00])
            self.assertEqual(ctx.get(dut.swo_mode_out), 0x12)

            # 3. DAP_SWO_Baudrate (0x19)
            await send_packet(ctx, [0x19, 0x00, 0xC2, 0x01, 0x00])
            resp = await receive_response(ctx)
            self.assertEqual(resp[0], 0x19)
            self.assertEqual(ctx.get(dut.swo_baudrate_out), 115200)

        sim.run()

if __name__ == "__main__":
    unittest.main()
