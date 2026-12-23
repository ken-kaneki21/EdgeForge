import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class BatchDAggregateTests(unittest.TestCase):
    def setUp(self):
        self.a=json.loads((ROOT/'examples/batch_d_aggregate.json').read_text(encoding='utf-8'))
    def test_schema(self):
        a=self.a; self.assertEqual(a['schema'],'edgeforge.batch_d.aggregate.v1'); self.assertEqual(a['batch'],'D-001');self.assertEqual(set(a['negative_results']),{'P1','P2','P3'})
        self.assertEqual(a['outcome_vocabulary'],['SUPPORTED','NOT SUPPORTED','INCONCLUSIVE','BLOCKED'])
        for h in a['sources']['members'].values(): self.assertRegex(h,r'^[0-9a-f]{64}$')
        for k in ('run_d002_report_zip_sha256','supplement_report_zip_sha256'): self.assertRegex(a['sources'][k],r'^[0-9a-f]{64}$')
        for arm in ('rerun','vs_B'):
            for k in ('n_used','correctness_flips','answer_text_flips'): self.assertIs(type(a['N3'][arm][k]),int)
            self.assertEqual(len(a['N3'][arm]['correctness_flip_wilson95']),2)
        self.assertIs(type(a['N3']['noise_floor']),float);self.assertEqual(set(a['N3']['per_dataset']),{'gsm8k','arc'})
        for split in ('development','holdout'):
            for arm in ('F1','F2','F3'):
                for k in ('recovered','n','losses'): self.assertIs(type(a['N1'][split][arm][k]),int)
        self.assertIs(type(a['T1_R3']['moved_bytes']),int);self.assertIs(type(a['T1_R3']['head_on_gpu_at_11']),bool)
        self.assertIs(type(a['P2']['valid_pairs']),int);self.assertEqual(len(a['P2']['ci95']),2)
        self.assertIs(type(a['N10']['coverage_recorded']),bool)
        for k in ('P1','P2','P3'): self.assertEqual(a[k]['verdict'],'NOT SUPPORTED'); self.assertEqual(a['negative_results'][k],a[k]['verdict'])
        self.assertEqual(a['N1']['verdict_H1'],'SUPPORTED');self.assertTrue(a['T1_R3']['head_on_gpu_at_11'])
        for k in ('cpu_samples_GB_s','gpu_samples_GB_s'): self.assertEqual(len(a['P1'][k]),5)
    def test_published_rounding(self):
        a=self.a; n=a['N3']; f=a['N1']['holdout']['F1']; t=a['T1_R3']; p=a['P2']; q=a['P3']; b=a['P1']
        self.assertEqual((n['rerun']['n_used'],n['rerun']['correctness_flips'],n['rerun']['answer_text_flips']),(200,0,0));self.assertEqual(round(n['rerun']['correctness_flip_wilson95'][1]*100,1),1.9)
        self.assertEqual((n['vs_B']['n_used'],n['vs_B']['correctness_flips'],n['vs_B']['answer_text_flips']),(160,1,85));self.assertEqual([round(x*100,1) for x in n['vs_B']['correctness_flip_wilson95']],[0.1,3.5]);self.assertEqual(n['noise_floor']*100,0.625);self.assertEqual(round(n['vs_B']['correctness_flips']/n['vs_B']['n_used']*100,1),0.6);self.assertEqual(round(n['vs_B']['answer_text_flips']/n['vs_B']['n_used']*100),53)
        self.assertEqual((t['moved_layers'],t['moved_bytes'],round(t['cuda0_delta_MiB'],1)),([19,20,21],385355264,367.5))
        self.assertEqual((round(b['cpu_median_GB_s'],1),round(b['gpu_median_GB_s'],1),b['cpu_range'],b['gpu_min']),(33.8,114.5,[28,31],110))
        self.assertEqual((round(p['predicted_ms'],2),round(p['measured_ms'],2),[round(x,2) for x in p['ci95']],p['valid_pairs']),(8.02,11.36,[9.90,12.52],10))
        self.assertEqual((round(q['gain_percent'],1),round(q['median_tps_11'],2),round(q['median_tps_14'],2),q['threshold_percent'],q['lock_trials_pass']),(11.4,8.99,10.01,9.7,20))
        self.assertEqual((a['R1']['tokens'],round(a['R1']['gain_percent'],1)),(128,9.5));self.assertEqual((f['recovered'],f['n'],f['losses'],round(100*f['recovered']/f['n']),[round(100*x) for x in f['wilson95']],format(f['holm_p'],'.1e')),(23,62,0,37,[26,50],'7.2e-07'))
        self.assertEqual((a['N1']['identical_answer_text_traces'],a['N1']['identical_correctness_traces'],a['N1']['n_traces']),(91,98,99));self.assertEqual(a['N10']['warning_matches'],0);self.assertEqual(a['N10']['archives_scanned'],3);self.assertFalse(a['N10']['coverage_recorded']);self.assertEqual(a['N10']['outcome'],'NOT_FOUND');self.assertEqual(a['batch_F'],'NOT RUN (earlier reason, N10 warning absent, withdrawn 2026-12-23)')
        fix=a['N10']['correction']; self.assertEqual((fix['outcome'],fix['native_check'],fix['batch_d_logs_with_warning'],fix['date']),('PRESENT','PRESENT',4,'2026-12-23'));self.assertRegex(fix['check_receipt_sha256'],r'^[0-9a-f]{64}$')
        self.assertEqual((round(p['predicted_ms'],1),round(p['measured_ms'],1),round(p['residual_ms'],1)),(8.0,11.4,3.3));self.assertEqual(round(p['predicted_ms']/p['measured_ms']*100,-1),70)
        self.assertEqual((round(p['sensitivity_64token']['measured_ms'],2),[round(x,2) for x in p['sensitivity_64token']['ci95']]),(11.19,[9.75,12.33]))
        self.assertEqual((a['N1']['pooled_F1']['recovered'],a['N1']['pooled_F1']['n']),(36,99))
        self.assertEqual(a['N1']['by_family']['holdout']['reasoning'],{'recovered':20,'n':20});self.assertEqual(a['N1']['by_family']['development']['reasoning'],{'recovered':2,'n':10})
        self.assertEqual(a['N1']['prior_recovery_percent'],[10,30]);self.assertEqual(p['tokens_per_trial'],64);self.assertEqual(round(p['session_idle_gpu_c']['run_d002']-p['session_idle_gpu_c']['supplement'],1),2.2)
        self.assertEqual(a['hardware_card']['ram_peak_GB_s'],51.2);self.assertEqual(a['hardware_card']['gpu_spec_bandwidth_GB_s'],[128,192])
        text=(ROOT/'README.md').read_text(encoding='utf-8'); self.assertIn('identical answer text on 91 of 99 traces and identical correctness outcomes on 98 of 99 traces',text)
        for needle in ('0/200 correctness changes','1/160 correctness changes','385,355,264 B','CPU 33.8 GB/s','GPU 114.5 GB/s','8.02 ms/token','11.36 ms/token','9.90–12.52','+11.4% (8.99 → 10.01 tokens/s)','23/62 recovered','7.2 × 10⁻⁷','+9.5% from 11 to 14 layers'):self.assertIn(needle,text)
        # Compare every result cell in the actual R2 table, not just isolated substrings.
        section=text.split('### Batch D: noise floor, placement decomposition and answer forcing',1)[1].split('![Batch D:',1)[0]
        table=[line.strip('|').split('|') for line in section.splitlines() if line.startswith('| ')]
        actual=[(r[1].strip(),r[2].strip()) for r in table[1:]]
        rr=n['rerun']; vb=n['vs_B']; ci=rr['correctness_flip_wilson95']; bc=vb['correctness_flip_wilson95']; fc=f['wilson95'];mant,exp=format(f['holm_p'],'.1e').split('e');power=str(int(exp)).translate(str.maketrans('-0123456789','⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))
        expected=[
            (f'{rr["correctness_flips"]}/{rr["n_used"]} correctness changes (95% CI {ci[0]*100:g}–{ci[1]*100:.1f}%); {rr["answer_text_flips"]}/{rr["n_used"]} wording changes','Descriptive'),
            (f'{vb["correctness_flips"]}/{vb["n_used"]} correctness changes ({vb["correctness_flips"]/vb["n_used"]*100:.1f}%, CI {bc[0]*100:.1f}–{bc[1]*100:.1f}%); {vb["answer_text_flips"]}/{vb["n_used"]} wording changes',f'Descriptive; floor {n["noise_floor"]*100:g}%'),
            (f'Layers {min(t["moved_layers"])}–{max(t["moved_layers"])}, {t["moved_bytes"]:,} B ({t["cuda0_delta_MiB"]:.1f} MiB), matching the change in GPU model buffer; output head on the GPU at 11 layers','Confirmed'),
            (f'CPU {b["cpu_median_GB_s"]:.1f} GB/s (predicted {b["cpu_range"][0]}–{b["cpu_range"][1]}); GPU {b["gpu_median_GB_s"]:.1f} GB/s (predicted ≥{b["gpu_min"]})',b['verdict']),
            (f'Predicted {p["predicted_ms"]:.2f} ms/token; measured {p["measured_ms"]:.2f} ms/token (95% CI {p["ci95"][0]:.2f}–{p["ci95"][1]:.2f}), {p["valid_pairs"]} matched pairs',p['verdict']),
            (f'+{q["gain_percent"]:.1f}% ({q["median_tps_11"]:.2f} → {q["median_tps_14"]:.2f} tokens/s)',q['verdict']),
            (f'+{a["R1"]["gain_percent"]:.1f}% from 11 to 14 layers','Descriptive'),
            (f'{f["recovered"]}/{f["n"]} recovered ({f["recovered"]/f["n"]*100:.0f}%, CI {fc[0]*100:.0f}–{fc[1]*100:.0f}%), {f["losses"]} lost; exact McNemar, Holm-adjusted p = {mant} × 10{power}',a['N1']['verdict_H1']),
            (f'Present in {fix["batch_d_logs_with_warning"]} Batch D logs (corrected 23 December 2026)','Descriptive; conditional rebuild (Batch F) not run')]
        self.assertEqual(actual,expected)
        self.assertIn(f'{rr["n_used"]} Batch C items',table[1][0]);self.assertIn(f'{vb["n_used"]} matched items',table[2][0]);self.assertIn(f'+{q["threshold_percent"]:g}%',table[6][0]);self.assertIn(f'{a["R1"]["tokens"]} tokens',table[7][0])
        # R3 also preserves pre-D context; do not fabricate these historical values in the new aggregate.
        self.assertIn('assumed bandwidths (38.4/96 GB/s) predicted **+5.7%**, and per-tensor accounting **+6.57%**, against a measured **+9.73%** (replicated at **+10.69%**).',text)
        historical={x['configuration']:x['median_decode_tps'] for x in json.loads((ROOT/'examples/phase0_aggregate.json').read_text(encoding='utf-8'))}
        self.assertEqual(round((historical['14']/historical['11']-1)*100,2),9.73)
        replication=json.loads((ROOT/'examples/placement_replication.json').read_text(encoding='utf-8'))
        self.assertEqual(round(replication['offline_audit']['manual_14_vs_11_gain_pct'],2),10.69)
        self.assertIn(f'{b["cpu_median_GB_s"]:.1f} GB/s** effective on the CPU and **{b["gpu_median_GB_s"]:.1f} GB/s** on the GPU',text)
        self.assertIn(f'**{p["measured_ms"]:.1f} ms per token** (95% CI {p["ci95"][0]:.1f}–{p["ci95"][1]:.1f})',text)
    def test_chart_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'chart.svg';cmd=[sys.executable,'-B',str(ROOT/'scripts/plot_batch_d.py'),'--out',str(p)];subprocess.run(cmd,check=True);first=p.read_bytes();subprocess.run(cmd,check=True);self.assertEqual(first,p.read_bytes());self.assertEqual(first,(ROOT/'docs/assets/batch_d.svg').read_bytes())
if __name__=='__main__':unittest.main()
