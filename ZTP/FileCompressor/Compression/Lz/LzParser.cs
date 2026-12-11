using FileCompressor.Compression.Lz.Matching;

namespace FileCompressor.Compression.Lz;

public class LzParser : ILzParser
{
    private const int FastModeMaxQuality = 5;
    private const int SkipShift = 6;

    private readonly IMatchLengthCounter counter;

    public LzParser(IMatchLengthCounter counter)
    {
        this.counter = counter;
    }

    public void Parse(ArraySegment<byte> data, int quality, ISequenceWriter writer)
    {
        bool thorough = quality > FastModeMaxQuality;
        var bytes = data.Array;
        int end = data.Offset + data.Count;
        using var finder = new HashChainMatchFinder(data, counter, 1 << quality);

        int pos = data.Offset;
        int anchor = pos;

        while (pos + LzFormat.MinMatch <= end)
        {
            var match = finder.Find(pos);
            finder.Insert(pos);

            if (match.Length < LzFormat.MinMatch)
            {
                pos += thorough ? 1 : 1 + ((pos - anchor) >> SkipShift);
                continue;
            }

            writer.WriteSequence(bytes.AsSpan(anchor, pos - anchor), match);

            if (thorough)
            {
                for (int i = pos + 1; i < pos + match.Length && i + LzFormat.MinMatch <= end; i++)
                    finder.Insert(i);
            }
            else if (pos + match.Length - 2 + LzFormat.MinMatch <= end)
            {
                finder.Insert(pos + match.Length - 2);
            }

            pos += match.Length;
            anchor = pos;
        }

        writer.WriteLastLiterals(bytes.AsSpan(anchor, end - anchor));
    }
}
