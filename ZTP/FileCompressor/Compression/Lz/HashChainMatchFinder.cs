using System.Buffers;
using System.Buffers.Binary;
using FileCompressor.Compression.Lz.Matching;

namespace FileCompressor.Compression.Lz;

public sealed class HashChainMatchFinder : IDisposable
{
    private const int NiceMatch = 256;
    private const int MaxOffset = 65535;
    private const int WindowMask = 65535;
    private const int HashBits = 16;

    private readonly byte[] data;
    private readonly int end;
    private readonly IMatchLengthCounter counter;
    private readonly int maxAttempts;
    private readonly int[] head;
    private readonly int[] prev;

    public HashChainMatchFinder(ArraySegment<byte> segment, IMatchLengthCounter counter, int maxAttempts)
    {
        data = segment.Array;
        end = segment.Offset + segment.Count;
        this.counter = counter;
        this.maxAttempts = maxAttempts;
        head = ArrayPool<int>.Shared.Rent(1 << HashBits);
        prev = ArrayPool<int>.Shared.Rent(WindowMask + 1);
        head.AsSpan(0, 1 << HashBits).Fill(-1);
    }

    public Match Find(int pos)
    {
        int bestLength = 0;
        int bestOffset = 0;
        int candidate = head[Hash(pos)];
        var current = data.AsSpan(pos, end - pos);

        for (int attempt = 0; attempt < maxAttempts && candidate >= 0 && pos - candidate <= MaxOffset; attempt++)
        {
            if (data[candidate + bestLength] == data[pos + bestLength])
            {
                int length = counter.Count(data.AsSpan(candidate, current.Length), current);
                if (length > bestLength)
                {
                    bestLength = length;
                    bestOffset = pos - candidate;
                    if (length >= NiceMatch || length == current.Length)
                        break;
                }
            }

            int next = prev[candidate & WindowMask];
            if (next >= candidate)
                break;

            candidate = next;
        }

        return new Match(bestLength, bestOffset);
    }

    public void Insert(int pos)
    {
        int hash = Hash(pos);
        prev[pos & WindowMask] = head[hash];
        head[hash] = pos;
    }

    public void Dispose()
    {
        ArrayPool<int>.Shared.Return(head);
        ArrayPool<int>.Shared.Return(prev);
    }

    private int Hash(int pos)
    {
        uint value = BinaryPrimitives.ReadUInt32LittleEndian(data.AsSpan(pos));
        return (int)((value * 2654435761u) >> (32 - HashBits));
    }
}
