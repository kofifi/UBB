namespace FileCompressor.Compression.Lz;

public interface ISequenceWriter
{
    void WriteSequence(ReadOnlySpan<byte> literals, Match match);

    void WriteLastLiterals(ReadOnlySpan<byte> literals);
}
