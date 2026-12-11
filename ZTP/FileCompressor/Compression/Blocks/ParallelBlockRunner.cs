using System.Runtime.ExceptionServices;

namespace FileCompressor.Compression.Blocks;

public class ParallelBlockRunner : IBlockRunner
{
    public void Run(int count, Action<int> work)
    {
        if (count <= 1)
        {
            for (int i = 0; i < count; i++)
                work(i);
            return;
        }

        try
        {
            Parallel.For(0, count, work);
        }
        catch (AggregateException error)
        {
            ExceptionDispatchInfo.Capture(error.InnerExceptions[0]).Throw();
        }
    }
}
