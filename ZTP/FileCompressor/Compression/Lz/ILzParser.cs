namespace FileCompressor.Compression.Lz;

public interface ILzParser
{
    void Parse(ArraySegment<byte> data, int quality, ISequenceWriter writer);
}
