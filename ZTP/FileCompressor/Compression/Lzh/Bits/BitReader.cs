using System.Buffers.Binary;

namespace FileCompressor.Compression.Lzh.Bits;

public ref struct BitReader
{
    private readonly ReadOnlySpan<byte> data;
    private int position;
    private ulong bits;
    private int count;

    public BitReader(ReadOnlySpan<byte> data)
    {
        this.data = data;
    }

    public long BitsConsumed => (long)position * 8 - count;

    public uint Peek(int length)
    {
        if (count < length)
            Refill();

        return (uint)(bits & ((1UL << length) - 1));
    }

    public void Skip(int length)
    {
        bits >>= length;
        count -= length;
    }

    public uint Read(int length)
    {
        if (length == 0)
            return 0;

        uint value = Peek(length);
        Skip(length);
        return value;
    }

    private void Refill()
    {
        if (position + 8 <= data.Length)
        {
            bits |= BinaryPrimitives.ReadUInt64LittleEndian(data.Slice(position)) << count;
            int bytes = (63 - count) >> 3;
            position += bytes;
            count += bytes * 8;
            return;
        }

        while (count <= 56)
        {
            if (position < data.Length)
                bits |= (ulong)data[position] << count;

            position++;
            count += 8;
        }
    }
}
