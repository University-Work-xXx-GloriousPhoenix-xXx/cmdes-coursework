namespace PetriObj;

public sealed class Transition(string name, Func<double> delay, int priority = 0)
{
    private readonly List<Place> _inputs = [];
    private readonly List<Place> _informational = [];
    private readonly List<Place> _outputs = [];

    private double _busyTime;
    private double _period;

    public string Name { get; } = name;
    public int Priority { get; } = priority;

    public double NextTime { get; private set; } = double.PositiveInfinity;
    private bool Busy => NextTime < double.PositiveInfinity;

    public double MeanBusy => _period > 0 ? _busyTime / _period : Busy ? 1 : 0;
    public int Exited { get; private set; }

    public event Action<double>? OnEnter;
    public event Action<double>? OnExit;

    public Transition In(Place place) { _inputs.Add(place); return this; }

    public Transition Info(Place place) { _informational.Add(place); return this; }

    public Transition Out(Place place) { _outputs.Add(place); return this; }

    internal IEnumerable<Place> Places => _inputs.Concat(_informational).Concat(_outputs);

    internal bool CanFire =>
        !Busy && _inputs.All(p => p.Marks > 0) && _informational.All(p => p.Marks > 0);

    internal void Enter(double time)
    {
        foreach (var place in _inputs) place.Remove();
        NextTime = time + delay();
        OnEnter?.Invoke(time);
    }

    internal void Exit(double time)
    {
        NextTime = double.PositiveInfinity;
        foreach (var place in _outputs) place.Add();
        Exited++;
        OnExit?.Invoke(time);
    }

    internal void Accumulate(double dt)
    {
        if (Busy) _busyTime += dt;
        _period += dt;
    }

    internal void ResetStatistics()
    {
        _busyTime = _period = 0;
        Exited = 0;
    }
}
