namespace FileCompressor.Compression.Lzh;

public static class LzhFormat
{
    public const int HeaderSize = 12;
    public const int MaxOutputSize = 256 * 1024 * 1024;
    public const int MaxCodeLength = 15;
    public const int CodeLengthBits = 4;

    public const int EndOfStream = 256;
    public const int FirstLengthSymbol = 257;
    public const int LengthCodes = 28;
    public const int LiteralLengthSymbols = FirstLengthSymbol + LengthCodes;
    public const int DistanceSymbols = 17;

    public static ReadOnlySpan<byte> Magic => "LZH1"u8;

    public static CompressionException Invalid() => new("not a valid .lzh file");
}
