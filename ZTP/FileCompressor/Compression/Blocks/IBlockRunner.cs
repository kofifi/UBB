namespace FileCompressor.Compression.Blocks;

public interface IBlockRunner
{
    void Run(int count, Action<int> work);
}
