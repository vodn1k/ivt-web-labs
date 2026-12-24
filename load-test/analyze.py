"""Build charts and a report exclusively from saved measured results."""
from pathlib import Path
import json,statistics,csv,html,hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
O=Path(__file__).resolve().parent
rows=json.loads((O/'results.json').read_text());env=json.loads((O/'environment.json').read_text())
assert len(rows)==36, f'Incomplete benchmark: {len(rows)}/36'
assert all(r['completed']==24 and r['failed']==0 and r['non_2xx']==0 for r in rows)
frames=['fastapi','starlette','aiohttp'];endpoints=['high_cpu_endpoint','high_cpu_endpoint_fixed'];colors=['#2563a6','#c65b32','#27836a']
summary=[];health=[]
for framework in frames:
 for endpoint in endpoints:
  for concurrency in [1,4]:
   group=[r for r in rows if r['framework']==framework and r['endpoint']==endpoint and r['concurrency']==concurrency]
   assert len(group)==3
   durations=[]
   for r in group:
    name=f"{framework}-{endpoint}-c{concurrency}-r{r['repeat']}.tsv"
    raw=(O/'raw'/name).read_text().replace('\\t','\t')
    samples=list(csv.DictReader(raw.splitlines(),delimiter='\t'));assert len(samples)==24
    durations.extend(float(v['ttime']) for v in samples)
   summary.append(dict(framework=framework,endpoint=endpoint,concurrency=concurrency,median_rps=statistics.median(r['rps'] for r in group),min_rps=min(r['rps'] for r in group),max_rps=max(r['rps'] for r in group),pooled_p50_ms=float(np.percentile(durations,50)),pooled_p95_ms=float(np.percentile(durations,95)),pooled_p99_ms=float(np.percentile(durations,99)),samples=len(durations)))
  probes=json.loads((O/'raw'/f'{framework}-{endpoint}-health-probes.json').read_text());latencies=[p['latency_ms'] for p in probes]
  health.append(dict(framework=framework,endpoint=endpoint,count=len(probes),errors=sum(p['status']!=200 for p in probes),p50_ms=float(np.percentile(latencies,50)),p95_ms=float(np.percentile(latencies,95)),max_ms=max(latencies)))
(O/'summary.json').write_text(json.dumps({'groups':summary,'health_probes':health},indent=2))
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
for i,framework in enumerate(frames):
 for j,endpoint in enumerate(endpoints):
  group=[r for r in summary if r['framework']==framework and r['endpoint']==endpoint]
  x=np.array([r['concurrency'] for r in group]);y=np.array([r['median_rps'] for r in group]);err=np.array([[r['median_rps']-r['min_rps'] for r in group],[r['max_rps']-r['median_rps'] for r in group]])
  label=framework+(' / blocking' if j==0 else ' / to_thread')
  axes[0].errorbar(x,y,yerr=err,color=colors[i],linestyle='-' if j==0 else '--',marker='o' if j==0 else 's',capsize=3,label=label)
  axes[1].plot(x,[r['pooled_p95_ms'] for r in group],color=colors[i],linestyle='-' if j==0 else '--',marker='o' if j==0 else 's',label=label)
for ax in axes:ax.set_xlabel('Concurrent clients');ax.set_xticks([1,4]);ax.grid(alpha=.2)
axes[0].set_ylabel('Requests / second');axes[0].set_title('Median RPS, min/max of 3 runs');axes[1].set_ylabel('Latency, ms');axes[1].set_title('Pooled p95: 72 requests per group');axes[0].legend(fontsize=8)
fig.savefig(O/'throughput-latency.png',dpi=180);fig.savefig(O/'throughput-latency.svg');plt.close(fig)
fig,ax=plt.subplots(figsize=(9,4.5),layout='constrained');positions=np.arange(3);width=.32
for j,endpoint in enumerate(endpoints):
 group=[r for r in health if r['endpoint']==endpoint];ax.bar(positions+(j-.5)*width,[r['p95_ms'] for r in group],width,label='blocking' if j==0 else 'to_thread',color=['#c65b32','#2563a6'][j])
 for i,r in enumerate(group):ax.text(i+(j-.5)*width,r['p95_ms']+8,f"n={r['count']}",ha='center',fontsize=9)
ax.set_xticks(positions,frames);ax.set_ylabel('GET / latency p95, ms');ax.set_title('Lightweight endpoint during 16 CPU requests, c=4');ax.legend();ax.grid(axis='y',alpha=.2);fig.savefig(O/'health-responsiveness.png',dpi=180);fig.savefig(O/'health-responsiveness.svg');plt.close(fig)
versions={line.split('==')[0]:line.split('==')[1] for line in (O/'requirements.lock').read_text().splitlines() if '==' in line}
css='''@page{size:A4;margin:17mm}body{font:14px/1.45 Georgia,serif;color:#182331;max-width:1000px;margin:25px auto}h1{font-size:26px}h2{font-size:20px;color:#20486b}pre{font:11px/1.4 monospace;background:#eef3f7;padding:12px;white-space:pre-wrap;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;font-size:11px}td,th{border:1px solid #c5cfd8;padding:6px}figure{margin:14px 0;break-inside:avoid}img{max-width:100%}figcaption{font-size:12px;color:#425365}section{break-before:page}@media print{body{margin:0;font-size:12px}table{font-size:9px}}'''
body=['<h1>Нагрузочное тестирование REST API</h1><p>Каменский Ярослав, 3об_ИВТ-2/24. Moodle 1332197. Измерения '+env['recorded_at']+'</p>',
'<h2>Исходник и цель</h2><p>Доступен оригинальный Colab: <a href="https://colab.research.google.com/drive/1RtICYQT8v2ZVflrfwC58eKtx68H9gryk">ноутбук задания</a>. Его неизменённая копия original-colab.ipynb приложена. Сравниваются high_cpu_endpoint и high_cpu_endpoint_fixed: один и тот же Python-цикл из 10 000 000 сложений выполняется прямо в async обработчике либо через await asyncio.to_thread. Добавлены два фреймворка: Starlette и aiohttp.</p>',
'<pre>total = 0\nfor i in range(10_000_000):\n    total += i\n# Проверенная сумма: 49_999_995_000_000</pre>',
'<p>Это реальный локальный эксперимент. Внешние ресурсы не нагружались. Количество пользователей, максимальная ёмкость и производительность промышленной системы не заявляются.</p>',
'<h2>Стенд и настройки</h2><p>'+html.escape(env['processor']+', '+env['platform']+', '+env['logical_cpus']+' логических CPU; Python '+env['python'].split()[0])+'. Генератор и сервер работают на одной машине. Каждый сервер запускается отдельно, один процесс, без reload; FastAPI и Starlette через Uvicorn с asyncio+h11, aiohttp через web.run_app. Нет ограничений CPU affinity, фоновая нагрузка ОС не контролируется.</p>',
'<p>Версии: '+', '.join(k+' '+versions[k] for k in ['fastapi','starlette','aiohttp','uvicorn'])+'. Полный requirements.lock приложен. ApacheBench 2.3. Адреса жёстко заданы как 127.0.0.1:18810–18812.</p>',
'<p>Для каждой из шести пар framework/endpoint: concurrency 1 и 4, по 24 запроса, три повтора. Всего 36 прогонов и 864 измеренных CPU-запроса. Порядок сочетаний внутри каждого фреймворка перемешан с seed=1153319. Сначала выполнены readiness и по одному прогревочному CPU-запросу каждого варианта с проверкой суммы. Keep-Alive не включён, таймаут 60 секунд. Ответ fixed содержит дополнительный текст оригинального Colab, поэтому его длина немного больше.</p>',
'<pre>ab -n 24 -c 4 -s 60 -g raw/run.tsv http://127.0.0.1:18810/high_cpu_endpoint</pre>',
'<p>RPS показан как медиана трёх прогонов, интервалы min/max. Процентили рассчитаны NumPy по 72 фактическим ttime из ab -g для каждой группы, а не усреднены между прогонами. Разрешение этих сырых задержек составляет 1 мс. Малый размер выборки делает p99 нестабильным; это учебное сравнение, не SLA.</p>']
body.append('<section><h2>Результаты CPU-маршрутов</h2><figure><img src="throughput-latency.png"><figcaption>Графики построены из results.json и 36 сырых файлов ab. Сплошная линия: блокирующий вариант, пунктир: asyncio.to_thread.</figcaption></figure><table><tr><th>Framework</th><th>Вариант</th><th>c</th><th>RPS median</th><th>p50 ms</th><th>p95 ms</th><th>p99 ms</th></tr>')
for r in summary:body.append('<tr>'+''.join('<td>'+str(v)+'</td>' for v in [r['framework'],'thread' if r['endpoint'].endswith('fixed') else 'blocking',r['concurrency'],f"{r['median_rps']:.2f}",f"{r['pooled_p50_ms']:.1f}",f"{r['pooled_p95_ms']:.1f}",f"{r['pooled_p99_ms']:.1f}"])+'</tr>')
body.append('</table><p>Во всех 36 прогонах Complete requests=24, Failed requests=0, Non-2xx responses=0. Это проверено автоматически перед построением отчёта.</p></section>')
body.append('<section><h2>Отзывчивость лёгкого маршрута</h2><p>Отдельно для каждого варианта ab отправлял 16 CPU-запросов с c=4. Одновременно другой клиент последовательно обращался к GET / с паузой 50 мс между завершёнными запросами. Эти шесть серий не включены в основную таблицу RPS. Данные probes сохранены отдельно. Это закрытая последовательность проб: более медленные ответы уменьшают количество измерений; равные временные окна и одинаковая частота поступления не гарантированы.</p><figure><img src="health-responsiveness.png"><figcaption>Настоящие измеренные задержки health-маршрута; n показывает малое число проб в серии.</figcaption></figure><table><tr><th>Framework</th><th>Вариант</th><th>n</th><th>p50 ms</th><th>p95 ms</th><th>Ошибки</th></tr>')
for r in health:body.append('<tr>'+''.join('<td>'+str(v)+'</td>' for v in [r['framework'],'thread' if r['endpoint'].endswith('fixed') else 'blocking',r['count'],f"{r['p50_ms']:.1f}",f"{r['p95_ms']:.1f}",r['errors']])+'</tr>')
body.append('</table></section>')
body.append('<h2>Выводы</h2><p>В данном опыте перенос чистого Python CPU-цикла в поток не увеличил пропускную способность. Это согласуется с GIL обычного CPython: один процесс не получает параллельное выполнение Python-байткода на нескольких ядрах только благодаря to_thread. Добавляются переключения и расходы исполнителя. Увеличение concurrency до 4 преимущественно увеличивает ожидание, а не скорость вычисления.</p><p>Перенос работы в поток освобождает event loop между участками выполнения потока. Отдельные health-пробы показывают выигрыш отзывчивости лёгкого маршрута, но поток по-прежнему конкурирует за GIL; утверждение «вообще не блокирует» не означает нулевую задержку. Это и есть отличие отзывчивости от суммарного RPS.</p><p>Различия между FastAPI, Starlette и aiohttp в основном скрыты общей CPU-работой. Вложенная связь FastAPI со Starlette и разные серверные адаптеры не позволяют приписать всю разницу только фреймворку. Трёх коротких повторов недостаточно для надёжного рейтинга близких значений.</p><h2>Ограничения и дальнейшая работа</h2><p>Не проводились длительная проверка утечек, spike/soak, определение предельной нагрузки, сравнение нескольких процессов, TLS или удалённая сеть. Для масштабирования CPU разумно отдельно проверить пул процессов либо несколько серверных workers, сохранить равные ресурсы и увеличить длительность и число повторов. Для I/O-паузы уместен await asyncio.sleep; он не заменяет реальный CPU-цикл. В оригинальном Locust-примере есть database_endpoint без реализации; этот несуществующий маршрут не включался в сравнение.</p><h2>Воспроизведение</h2><pre>python3 -m venv .venv\n.venv/bin/python -m pip install -r requirements.lock\n.venv/bin/python benchmark.py\n.venv/bin/python analyze.py</pre><p>Команды запускаются из папки этой работы. Нужны macOS, /usr/sbin/ab и sysctl; для другой ОС адаптируйте только сбор метаданных и путь ab. Все сырые ответы и настройки приложены. Публикация и отправка в Moodle не выполнялись.</p>')
body.append('<h2>Источники и проверка</h2><p><a href="https://docs.python.org/3.12/library/asyncio-task.html#asyncio.to_thread">Python 3.12: asyncio.to_thread и ограничение GIL</a>; <a href="https://httpd.apache.org/docs/2.4/programs/ab.html">Apache HTTP Server: параметры и метрики ab</a>. Четыре unittest фактически пройдены: совпадение суммы с формулой, эквивалентность результатов двух обработчиков, целостность всех 36 прогонов и успешность записанных health-проб.</p>')
(O/'report.html').write_text('<!doctype html><html lang="ru"><meta charset="UTF-8"><title>Нагрузочное тестирование API</title><style>'+css+'</style><body>'+''.join(body)+'</body></html>')
print('Analyzed',len(rows),'runs;',sum(r['completed'] for r in rows),'requests; groups',len(summary));print(json.dumps(health,indent=2))
