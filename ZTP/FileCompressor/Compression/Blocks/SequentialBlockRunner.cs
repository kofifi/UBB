namespace FileCompressor.Compression.Blocks;

public class SequentialBlockRunner : IBlockRunner
{
    public void Run(int count, Action<int> work)
    {
        for (int i = 0; i < count; i++)
            work(i);
    }
}
