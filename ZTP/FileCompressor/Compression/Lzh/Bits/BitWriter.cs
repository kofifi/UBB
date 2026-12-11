using System.Buffers;
using System.Buffers.Binary;

namespace FileCompressor.Compression.Lzh.Bits;

public sealed class BitWriter : IDisposable
{
    private byte[] buffer;
    private int position;
    private ulong bits;
    private int count;

    public BitWriter(int capacity)
    {
        buffer = ArrayPool<byte>.Shared.Rent(Math.Max(capacity, 16));
    }

    public ReadOnlySpan<byte> Written => buffer.AsSpan(0, position);

    public void Write(uint value, int length)
    {
        bits |= (ulong)value << count;
        count += length;

        if (count >= 32)
        {
            Reserve(4);
            BinaryPrimitives.WriteUInt32LittleEndian(buffer.AsSpan(position), (uint)bits);
            position += 4;
            bits >>= 32;
            count -= 32;
        }
    }

    public void Finish()
    {
        while (count > 0)
        {
            Reserve(1);
            buffer[position++] = (byte)bits;
            bits >>= 8;
            count -= 8;
        }

        bits = 0;
        count = 0;
    }

    public void Dispose()
    {
        ArrayPool<byte>.Shared.Return(buffer);
        buffer = null;
    }

    private void Reserve(int bytes)
    {
        if (position + bytes <= buffer.Length)
            return;

        var bigger = ArrayPool<byte>.Shared.Rent(buffer.Length * 2);
        buffer.AsSpan(0, position).CopyTo(bigger);
        ArrayPool<byte>.Shared.Return(buffer);
        buffer = bigger;
    }
}
