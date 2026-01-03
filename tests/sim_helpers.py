from amaranth import Signal
from amaranth.sim import SimulatorContext
from amaranth.lib import data

class SmartInt(int):
    def __new__(cls, value, fields=None):
        instance = super().__new__(cls, value)
        instance.fields = fields or {}
        return instance
    def __getitem__(self, key):
        if key in self.fields:
            return self.fields[key]
        return super().__getitem__(key)

async def stream_put(ctx: SimulatorContext, stream, payload, first=None, last=None):
    ctx.set(stream.valid, 1)
    
    # Handle payload
    if hasattr(stream, 'payload'):
        target = stream.payload
        if isinstance(payload, dict):
            ctx.set(target, payload)
        elif hasattr(target, 'data'):
            ctx.set(target.data, payload)
        else:
            ctx.set(target, payload)
    else:
        ctx.set(stream, payload)

    # Handle first/last
    if first is not None:
        if hasattr(stream, 'first'):
            ctx.set(stream.first, first)
        elif hasattr(stream, 'payload') and hasattr(stream.payload, 'first'):
            ctx.set(stream.payload.first, first)
            
    if last is not None:
        if hasattr(stream, 'last'):
            ctx.set(stream.last, last)
        elif hasattr(stream, 'payload') and hasattr(stream.payload, 'last'):
            ctx.set(stream.payload.last, last)

    await ctx.tick().until(stream.ready == 1)

    ctx.set(stream.valid, 0)
    for obj in [stream, getattr(stream, 'payload', None)]:
        if obj is not None:
            if hasattr(obj, 'first'): ctx.set(obj.first, 0)
            if hasattr(obj, 'last'): ctx.set(obj.last, 0)

async def stream_get(ctx: SimulatorContext, stream, return_last=False):
    ctx.set(stream.ready, 1)

    signals_to_sample = [stream.payload]
    
    has_last_signal = False
    if hasattr(stream, 'last'):
        signals_to_sample.append(stream.last)
        has_last_signal = True
    
    samples = await ctx.tick().sample(*signals_to_sample).until(stream.valid == 1)
    ctx.set(stream.ready, 0)
    
    payload_sample = samples[0]
    
    # Extract fields and main data
    fields = {}
    main_data = 0
    
    if hasattr(payload_sample, '__getitem__'):
        # It's a view or something subscriptable
        try:
            # Try to get fields. For data.View we can't easily list them without layout.
            # But we can try to extract common ones.
            if hasattr(payload_sample, 'data'):
                main_data = int(payload_sample.data)
                fields['data'] = main_data
            
            # Extract other common fields used in tests
            for f in ['level', 'count', 'channel', 'first', 'last', 'is_id']:
                if hasattr(payload_sample, f):
                    fields[f] = int(getattr(payload_sample, f))
            
            # If main_data not found yet, try int(payload_sample)
            if 'data' not in fields:
                try:
                    main_data = int(payload_sample)
                except (TypeError, ValueError):
                    # If it has fields but can't be int(), maybe use the first field or 0
                    main_data = 0
        except Exception:
            main_data = int(payload_sample)
    else:
        main_data = int(payload_sample)
        
    last_val = 0
    if has_last_signal:
        last_val = samples[1]
    elif 'last' in fields:
        last_val = fields['last']

    res_payload = SmartInt(main_data, fields)
    
    if return_last:
        return res_payload, bool(last_val)
    else:
        return res_payload

async def send_packet(ctx: SimulatorContext, stream, packet):
    for i, e in enumerate(packet):
        await stream_put(ctx, stream, e, first=(i == 0), last=(i == len(packet) - 1))

async def recv_packet(ctx: SimulatorContext, stream):
    buf = []
    while True:
        payload, last = await stream_get(ctx, stream, return_last=True)
        buf.append(payload)
        if last:
            break
    return buf
async def dbgif_sim(ctx: SimulatorContext, dbgif):
    """
    Simulates the debug interface handshake (go/done).
    Models simple synchronous command execution with a 5-cycle delay.
    """
    ctx.set(dbgif.done, 0)
    while True:
        if ctx.get(dbgif.go):
            # Command received, indicate 'not done'
            ctx.set(dbgif.done, 0)
            # Wait for FSM to drop 'go'
            while ctx.get(dbgif.go): 
                await ctx.tick()
            
            # Simulate processing delay
            await ctx.tick().repeat(5)
            
            # Command finished
            ctx.set(dbgif.done, 1)
            await ctx.tick()
            ctx.set(dbgif.done, 0)
        else:
            await ctx.tick()
