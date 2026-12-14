// Час серії з 20 прогонів моделі (T = 200 000 с, перехідний період 2000 с), як в експериментах.
// Прогони виконуються послідовно в одному потоці, щоб порівнювати лише бібліотеки.
using System.Diagnostics;
using System.Globalization;
using MainlineChannel;

CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
var repeats = args.Length > 0 ? int.Parse(args[0]) : 10;
const int runs = 20;
const double end = 200_000, warmup = 2000;

double Series()
{
    var profit = 0.0;
    for (var seed = 1; seed <= runs; seed++)
        profit += new MainlineModel(new Parameters(), seed).Run(end, warmup).ProfitRate * 3600;
    return profit / runs;
}

var check = Series(); // розігрів JIT
for (var i = 0; i < repeats; i++)
{
    var allocated = GC.GetAllocatedBytesForCurrentThread();
    var sw = Stopwatch.StartNew();
    check = Series();
    sw.Stop();
    allocated = GC.GetAllocatedBytesForCurrentThread() - allocated;
    Console.WriteLine($"{sw.Elapsed.TotalMilliseconds:F1} {allocated / 1048576.0:F1} {check:F1}");
}
