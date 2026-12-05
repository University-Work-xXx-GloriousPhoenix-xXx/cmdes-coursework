namespace PetriObj;

public sealed class SampleStatistics
{
    private double _squaredDeviations;

    public int Count { get; private set; }
    public double Mean { get; private set; }
    public double StdDev => Count > 1 ? Math.Sqrt(_squaredDeviations / (Count - 1)) : 0;
    public double Min { get; private set; } = double.PositiveInfinity;
    public double Max { get; private set; } = double.NegativeInfinity;

    public void Add(double x)
    {
        Count++;
        var delta = x - Mean;
        Mean += delta / Count;
        _squaredDeviations += delta * (x - Mean);
        if (x < Min) Min = x;
        if (x > Max) Max = x;
    }

    public void Reset()
    {
        Count = 0;
        Mean = _squaredDeviations = 0;
        Min = double.PositiveInfinity;
        Max = double.NegativeInfinity;
    }
}
