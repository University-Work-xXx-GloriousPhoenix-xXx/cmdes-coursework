namespace PetriObj;

public sealed class PetriObject(string name)
{
    private readonly List<Transition> _transitions = [];

    public string Name { get; } = name;
    internal IReadOnlyList<Transition> Transitions => _transitions;
    internal IEnumerable<Place> Places => _transitions.SelectMany(t => t.Places).Distinct();

    public Transition this[string transitionName] => _transitions.Single(t => t.Name == transitionName);

    public Transition Add(Transition transition)
    {
        _transitions.Add(transition);
        return transition;
    }

    internal double NextTime => _transitions.Min(t => t.NextTime);

    internal void Output(double time)
    {
        foreach (var t in _transitions)
            if (t.NextTime == time)
                t.Exit(time);
    }

    internal bool Input(double time, Random random)
    {
        var fired = false;
        while (true)
        {
            var enabled = _transitions.Where(t => t.CanFire).ToList();
            if (enabled.Count == 0) return fired;
            Conflict(enabled, random).Enter(time);
            fired = true;
        }
    }

    /// <summary>
    /// Розв'язання конфлікту, як doConflikt у PetriSim: найбільший пріоритет, а серед
    /// переходів з однаковим пріоритетом — випадковий вибір з урахуванням ймовірностей.
    /// </summary>
    private static Transition Conflict(List<Transition> enabled, Random random)
    {
        if (enabled.Count == 1) return enabled[0];
        var top = enabled.Max(t => t.Priority);
        var candidates = enabled.Where(t => t.Priority == top).ToList();
        if (candidates.Count == 1) return candidates[0];

        var sum = candidates.Sum(t => t.Probability);
        var r = random.NextDouble() * sum;
        foreach (var t in candidates)
        {
            r -= t.Probability;
            if (r < 0) return t;
        }
        return candidates[^1];
    }
}
