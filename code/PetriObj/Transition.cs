namespace PetriObj;

public sealed class Transition(string name, Func<double> delay, int priority = 0)
{
    private readonly List<Place> _inputs = [];
    private readonly List<Place> _informational = [];
    private readonly List<Place> _holding = [];
    private readonly List<Place> _outputs = [];

    private double _busyTime;
    private double _period;

    public string Name { get; } = name;
    public int Priority { get; } = priority;

    public double NextTime { get; private set; } = double.PositiveInfinity;
    private bool Busy => NextTime < double.PositiveInfinity;

    public double MeanBusy => _period > 0 ? _busyTime / _period : Busy ? 1 : 0;
    public int Exited { get; private set; }
    public int Interrupted { get; private set; }

    public event Action<double>? OnEnter;
    public event Action<double>? OnExit;
    public event Action<double>? OnInterrupt;

    public Transition In(Place place) { _inputs.Add(place); return this; }

    public Transition Info(Place place) { _informational.Add(place); return this; }

    /// <summary>
    /// Дуга утримання: як інформаційна дуга, маркер у позиції потрібен для запуску і не
    /// забирається, але умова перевіряється весь час затримки. Якщо позиція втрачає маркер,
    /// запуск переходу переривається, а забрані маркери повертаються у вхідні позиції.
    /// </summary>
    public Transition Hold(Place place)
    {
        _holding.Add(place);
        place.AddHolder(this);
        return this;
    }

    public Transition Out(Place place) { _outputs.Add(place); return this; }

    internal IEnumerable<Place> Places => _inputs.Concat(_informational).Concat(_holding).Concat(_outputs);

    internal bool CanFire =>
        !Busy && _inputs.All(p => p.Marks > 0) && _informational.All(p => p.Marks > 0)
              && _holding.All(p => p.Marks > 0);

    internal void Enter(double time)
    {
        foreach (var place in _inputs) place.Remove();
        NextTime = time + delay();
        OnEnter?.Invoke(time);
        // a held place emptied by this firing interrupts the transitions that hold it
        foreach (var place in _inputs) place.InterruptHolders(time);
    }

    internal void Exit(double time)
    {
        NextTime = double.PositiveInfinity;
        foreach (var place in _outputs) place.Add();
        Exited++;
        OnExit?.Invoke(time);
    }

    internal void Interrupt(double time)
    {
        NextTime = double.PositiveInfinity;
        foreach (var place in _inputs) place.Add();
        Interrupted++;
        OnInterrupt?.Invoke(time);
    }

    internal bool InterruptedBy(Place place) => Busy && place.Marks == 0 && _holding.Contains(place);

    internal void Accumulate(double dt)
    {
        if (Busy) _busyTime += dt;
        _period += dt;
    }

    internal void ResetStatistics()
    {
        _busyTime = _period = 0;
        Exited = Interrupted = 0;
    }
}
