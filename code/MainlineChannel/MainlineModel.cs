using PetriObj;

namespace MainlineChannel;

public sealed class MainlineModel
{
    private readonly Parameters _p;
    private readonly Place _storage;
    private readonly Place _mainActive;
    private readonly Transition _processMain, _toProcessed, _toStorage, _processExtra;

    private readonly LinkedList<double> _queue = new();
    private double _mainMessage, _mainOutput, _extraMessage;

    public Model Model { get; init; }
    public SampleStatistics TransferTime { get; } = new();

    public event Action<double, double>? Delivered;

    public MainlineModel(Parameters p, int seed)
    {
        _p = p;
        var random = new Random(seed);

        var generator = Generator(random, out _storage);
        var breaks = BreaksRepair(random, out _mainActive, out var extraActive, out var transferActive);
        var main = Channel("Main channel", "Main", random, _storage, _mainActive, out var mainOutput);
        var extra = Channel("Extra channel", "Extra", random, _storage, extraActive, out _);
        var interruption = Interruption(mainOutput, _storage, transferActive);

        Model = new Model([generator, main, extra, interruption, breaks], random);

        _processMain = main["Process"];
        _toProcessed = interruption["To processed"];
        _toStorage = interruption["To storage"];
        _processExtra = extra["Process"];

        generator["Receive"].OnExit += t => _queue.AddLast(t);
        _processMain.OnEnter += _ => _mainMessage = Dequeue();
        _processMain.OnExit += _ => _mainOutput = _mainMessage;
        _toStorage.OnExit += _ => _queue.AddFirst(_mainOutput);
        _toProcessed.OnExit += t => Deliver(t, _mainOutput);
        _processExtra.OnEnter += _ => _extraMessage = Dequeue();
        _processExtra.OnExit += t => Deliver(t, _extraMessage);
        Model.StatisticsReset += TransferTime.Reset;
    }

    public Results Run(double endTime, double warmup = 0)
    {
        Model.Run(endTime, warmup);
        if (_queue.Count != _storage.Marks)
            throw new InvalidOperationException("Черга повідомлень не відповідає маркуванню Storage.");

        var period = endTime - warmup;
        int main = _toProcessed.Exited, extra = _processExtra.Exited, interrupted = _toStorage.Exited;
        var profit = main * (_p.ProfitMain - _p.PenaltyPerSecond * _p.K)
                   + extra * (_p.ProfitBackup - _p.PenaltyPerSecond * _p.K);

        return new Results(
            Period: period,
            TransmittedMain: main,
            TransmittedExtra: extra,
            Interrupted: interrupted,
            UtilizationMain: _processMain.MeanBusy,
            UtilizationExtra: _processExtra.MeanBusy,
            MainAvailability: _mainActive.Mean,
            MeanQueue: _storage.Mean,
            MaxQueue: _storage.Max,
            Profit: profit,
            TransferTimeMean: TransferTime.Mean,
            TransferTimeStdDev: TransferTime.StdDev,
            TransferTimeMin: TransferTime.Min,
            TransferTimeMax: TransferTime.Max);
    }

    private void Deliver(double time, double arrival)
    {
        TransferTime.Add(time - arrival);
        Delivered?.Invoke(time, time - arrival);
    }

    private double Dequeue()
    {
        var t = _queue.First!.Value;
        _queue.RemoveFirst();
        return t;
    }

    private PetriObject Generator(Random random, out Place storage)
    {
        var o = new PetriObject("Generator");
        var ready = new Place("Ready", 1);
        storage = new Place("Storage");
        o.Add(new Transition("Receive", Dist.Unif(random, _p.ArrivalMean, _p.ArrivalDev)))
            .In(ready).Out(ready).Out(storage);
        return o;
    }

    private PetriObject Channel(string name, string label, Random random,
        Place storage, Place active, out Place output)
    {
        var o = new PetriObject(name);
        var free = new Place($"{label} free", 1);
        output = new Place($"{label} output");
        o.Add(new Transition("Process", Dist.Unif(random, _p.TransmitMean, _p.TransmitDev), priority: 1))
            .In(storage).In(free).Info(active).Out(free).Out(output);
        return o;
    }

    private static PetriObject Interruption(Place mainOutput, Place storage, Place transferActive)
    {
        var o = new PetriObject("Interruption");
        var processed = new Place("Processed");
        var interrupted = new Place("Interrupted");
        o.Add(new Transition("To processed", Dist.Const(0)))
            .In(mainOutput).Out(processed);
        o.Add(new Transition("To storage", Dist.Const(0), priority: 1))
            .In(mainOutput).Info(transferActive).Out(storage).Out(interrupted);
        return o;
    }

    private PetriObject BreaksRepair(Random random,
        out Place mainActive, out Place extraActive, out Place transferActive)
    {
        var o = new PetriObject("Breaks&Repair");
        mainActive = new Place("Main active", 1);
        extraActive = new Place("Extra active");
        transferActive = new Place("Transfer active");
        var repaired = new Place("Repaired", 1);
        var broken = new Place("Broken");
        var toDeactivate = new Place("To deactivate");
        var toActivate = new Place("To activate");
        var toReactivate = new Place("To reactivate");

        o.Add(new Transition("Break timeout", Dist.Unif(random, _p.FailureMean + _p.K, _p.FailureDev)))
            .In(repaired).Out(toDeactivate).Out(broken).Out(transferActive);
        o.Add(new Transition("Deactivate main", Dist.Const(0)))
            .In(toDeactivate).In(mainActive).Out(toActivate);
        o.Add(new Transition("Activate extra", Dist.Const(_p.BackupStartup)))
            .In(toActivate).Out(extraActive);
        o.Add(new Transition("Repair timeout", Dist.Unif(random, _p.RepairMean, _p.RepairDev)))
            .In(broken).Out(repaired).Out(toReactivate);
        o.Add(new Transition("Reactivate main", Dist.Const(0)))
            .In(toReactivate).In(extraActive).In(transferActive).Out(mainActive);
        return o;
    }
}
