namespace FileCompressor.Compression.Lzh.Huffman;

public static class HuffmanLengths
{
    public static byte[] Build(int[] frequencies, int maxLength)
    {
        var weights = (int[])frequencies.Clone();

        while (true)
        {
            var depths = Depths(weights);
            if (depths.Max() <= maxLength)
                return depths.Select(d => (byte)d).ToArray();

            for (int i = 0; i < weights.Length; i++)
            {
                if (weights[i] > 0)
                    weights[i] = Math.Max(1, weights[i] >> 1);
            }
        }
    }

    private static int[] Depths(int[] weights)
    {
        int symbols = weights.Length;
        var depths = new int[symbols];
        var parent = new int[symbols * 2];
        var queue = new PriorityQueue<int, long>();

        for (int i = 0; i < symbols; i++)
        {
            if (weights[i] > 0)
                queue.Enqueue(i, weights[i]);
        }

        if (queue.Count == 0)
            return depths;

        if (queue.Count == 1)
        {
            depths[queue.Peek()] = 1;
            return depths;
        }

        int next = symbols;
        while (queue.Count > 1)
        {
            queue.TryDequeue(out int first, out long firstWeight);
            queue.TryDequeue(out int second, out long secondWeight);
            parent[first] = next;
            parent[second] = next;
            queue.Enqueue(next, firstWeight + secondWeight);
            next++;
        }

        int root = next - 1;
        for (int i = 0; i < symbols; i++)
        {
            if (weights[i] == 0)
                continue;

            for (int node = i; node != root; node = parent[node])
                depths[i]++;
        }

        return depths;
    }
}
