using System.Buffers.Binary;
using FileCompressor.Compression.Integrity;

namespace FileCompressor.Compression.Blocks;

public class BlockCompressor : ICompressor
{
    private readonly ICompressor inner;
    private readonly IBlockRunner runner;

    public BlockCompressor(ICompressor inner, IBlockRunner runner)
    {
        this.inner = inner;
        this.runner = runner;
    }

    public string Name => inner.Name;

    public byte[] Compress(byte[] data, int quality)
    {
        if (data.Length > BlockFormat.MaxOutputSize)
            throw new CompressionException("file is too large");

        int blockCount = BlockFormat.BlockCount(data.Length);
        var blocks = new byte[blockCount][];
        var checksums = new uint[blockCount];

        runner.Run(blockCount, i =>
        {
            var block = Slice(data, data.Length, i);
            checksums[i] = Crc32C.Compute(block);
            blocks[i] = inner.Compress(block.ToArray(), quality);
        });

        int tableSize = blockCount * BlockFormat.EntrySize;
        var output = new byte[BlockFormat.HeaderSize + tableSize + blocks.Sum(b => b.Length)];
        BlockFormat.Magic.CopyTo(output);
        BinaryPrimitives.WriteInt32LittleEndian(output.AsSpan(4), data.Length);

        int position = BlockFormat.HeaderSize + tableSize;
        for (int i = 0; i < blockCount; i++)
        {
            var entry = output.AsSpan(BlockFormat.HeaderSize + i * BlockFormat.EntrySize);
            BinaryPrimitives.WriteInt32LittleEndian(entry, blocks[i].Length);
            BinaryPrimitives.WriteUInt32LittleEndian(entry.Slice(4), checksums[i]);
            blocks[i].CopyTo(output, position);
            position += blocks[i].Length;
        }

        return output;
    }

    public byte[] Decompress(byte[] data)
    {
        if (!BlockFormat.IsContainer(data))
            throw BlockFormat.Invalid();

        int size = BinaryPrimitives.ReadInt32LittleEndian(data.AsSpan(4));
        if (size <= 0 || size > BlockFormat.MaxOutputSize)
            throw BlockFormat.Invalid();

        int blockCount = BlockFormat.BlockCount(size);
        int tableSize = blockCount * BlockFormat.EntrySize;
        if (data.Length < BlockFormat.HeaderSize + tableSize)
            throw BlockFormat.Invalid();

        var starts = new int[blockCount + 1];
        var checksums = new uint[blockCount];
        starts[0] = BlockFormat.HeaderSize + tableSize;

        for (int i = 0; i < blockCount; i++)
        {
            var entry = data.AsSpan(BlockFormat.HeaderSize + i * BlockFormat.EntrySize);
            int length = BinaryPrimitives.ReadInt32LittleEndian(entry);
            if (length <= 0 || length > data.Length - starts[i])
                throw BlockFormat.Invalid();

            checksums[i] = BinaryPrimitives.ReadUInt32LittleEndian(entry.Slice(4));
            starts[i + 1] = starts[i] + length;
        }

        if (starts[blockCount] != data.Length)
            throw BlockFormat.Invalid();

        var result = new byte[size];

        runner.Run(blockCount, i =>
        {
            var target = Slice(result, size, i);
            var block = inner.Decompress(data[starts[i]..starts[i + 1]]);
            if (block.Length != target.Count || Crc32C.Compute(block) != checksums[i])
                throw BlockFormat.Invalid();

            block.CopyTo(target.AsSpan());
        });

        return result;
    }

    private static ArraySegment<byte> Slice(byte[] data, int size, int index)
    {
        int start = index * BlockFormat.BlockSize;
        return new ArraySegment<byte>(data, start, Math.Min(BlockFormat.BlockSize, size - start));
    }
}
