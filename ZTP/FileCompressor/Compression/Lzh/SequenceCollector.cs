using System.Buffers;
using FileCompressor.Compression.Lz;

namespace FileCompressor.Compression.Lzh;

public sealed class SequenceCollector : ISequenceWriter, IDisposable
{
    private Sequence[] sequences;
    private int sequenceCount;
    private int position;

    public SequenceCollector(int blockLength)
    {
        sequences = ArrayPool<Sequence>.Shared.Rent(blockLength / 32 + 16);
    }

    public int[] LiteralLengthFrequencies { get; } = new int[LzhFormat.LiteralLengthSymbols];

    public int[] DistanceFrequencies { get; } = new int[LzhFormat.DistanceSymbols];

    public ReadOnlySpan<Sequence> Sequences => sequences.AsSpan(0, sequenceCount);

    public void WriteSequence(ReadOnlySpan<byte> literals, Match match)
    {
        CountLiterals(literals);
        LiteralLengthFrequencies[LzhFormat.FirstLengthSymbol + ValueCode.Symbol(match.Length - LzFormat.MinMatch)]++;
        DistanceFrequencies[ValueCode.Symbol(match.Offset - 1)]++;
        Add(new Sequence(position, literals.Length, match));
        position += literals.Length + match.Length;
    }

    public void WriteLastLiterals(ReadOnlySpan<byte> literals)
    {
        CountLiterals(literals);
        LiteralLengthFrequencies[LzhFormat.EndOfStream]++;
        Add(new Sequence(position, literals.Length, default));
        position += literals.Length;
    }

    public void Dispose()
    {
        ArrayPool<Sequence>.Shared.Return(sequences);
        sequences = null;
    }

    private void CountLiterals(ReadOnlySpan<byte> literals)
    {
        foreach (byte value in literals)
            LiteralLengthFrequencies[value]++;
    }

    private void Add(Sequence sequence)
    {
        if (sequenceCount == sequences.Length)
        {
            var bigger = ArrayPool<Sequence>.Shared.Rent(sequences.Length * 2);
            sequences.AsSpan().CopyTo(bigger);
            ArrayPool<Sequence>.Shared.Return(sequences);
            sequences = bigger;
        }

        sequences[sequenceCount++] = sequence;
    }

    public readonly record struct Sequence(int LiteralStart, int LiteralCount, Match Match);
}
