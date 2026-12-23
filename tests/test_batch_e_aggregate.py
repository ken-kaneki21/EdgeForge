"""Audit public Batch E aggregate and deterministic chart; no inference."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal

ROOT=Path(__file__).resolve().parents[1]
A=json.loads((ROOT/"examples/batch_e_aggregate.json").read_text(encoding="utf-8"))
README=(ROOT/"README.md").read_text(encoding="utf-8")
CLAIMS=(ROOT/"docs/CLAIMS.md").read_text(encoding="utf-8")


class BatchEAggregateTests(unittest.TestCase):
    def test_scope_counts_and_paired_consistency(self):
        self.assertEqual(A["schema"],"edgeforge.batch_e.aggregate.v1")
        self.assertEqual(A["scope"]["items_per_arm"],200)
        self.assertFalse(A["scope"]["holdout_used"])
        ref=A["accuracy"]["REF"]["correct"]
        self.assertIn(f"reference answered {ref} of 200 correctly ({ref/2:.1f}%)",README)
        for k,r in A["paired"].items():
            n=A["accuracy"][k]["n"]
            self.assertEqual(sum(r[x] for x in ("both_correct","both_wrong","reference_only","candidate_only")),n)
            self.assertEqual(r["both_correct"]+r["reference_only"],ref)
            self.assertEqual(r["both_correct"]+r["candidate_only"],A["accuracy"][k]["correct"])
            self.assertAlmostEqual(r["delta_pp"],100*(r["candidate_only"]-r["reference_only"])/n)

    def test_kld_rows_and_limits(self):
        t=A["thresholds"];self.assertEqual(A["scope"]["kld_positions"],4092)
        self.assertEqual(A["scope"]["kld_batch_size"],128)
        self.assertIn("4,092 token positions",README)
        self.assertIn("batches of 128 tokens",README)
        for k,v in A["kld"].items():
            inside=all(Decimal(v[x])<=Decimal(t[x]) for x in t)
            self.assertEqual(v["within_limits"],inside)
            self.assertIn(f"| {v['mean_kld_nats']} | {v['p999_kld_nats']} | {float(v['top1_flip_rate'])*100:.3f}% | {'Yes' if inside else 'No'} |",README)
        self.assertEqual({k for k,v in A["kld"].items() if v["within_limits"]},{"L12","L13"})

    def test_accuracy_rows(self):
        self.assertEqual(A["ni_margin_pp"],0.625)
        def sign(v): return f"{v:+.1f}".replace("-","\u2212")
        for k,r in A["paired"].items():
            label={"VQ4":"V cache at 4 bits","VQ8":"V cache at 8 bits","FAOFF":"Flash attention off"}[k]
            c=A["accuracy"][k]
            self.assertIn(f"| {label} | {c['correct']}/{c['n']} | {r['reference_only']} / {r['candidate_only']} | {sign(r['delta_pp'])} ({sign(r['ci95_pp'][0])} to {sign(r['ci95_pp'][1])}) | {r['holm_p']:.2f} | {r['ni_loss_upper_pp']:.1f} points | INCONCLUSIVE |",README)
            self.assertFalse(r["significant"])
            self.assertEqual(r["ni_verdict"],"INCONCLUSIVE")
        self.assertEqual(A["interpretation"]["kld_accuracy_agreement"],"INCONCLUSIVE")
        self.assertIn("KLD and paired accuracy agree | INCONCLUSIVE",CLAIMS)

    def test_post_hoc_and_cache_numbers(self):
        p=A["post_hoc"]
        self.assertTrue(p["not_frozen_test"])
        self.assertIn(f"In {p['gains_with_reference_cap_hit']} of the {p['gains_total']}",README)
        breakdown=", ".join(f"{p['excluding_either_cap_hit'][k]['lost']} / {p['excluding_either_cap_hit'][k]['gained']}" for k in ("VQ4","VQ8"))+" and "+f"{p['excluding_either_cap_hit']['FAOFF']['lost']} / {p['excluding_either_cap_hit']['FAOFF']['gained']}"
        self.assertIn(breakdown,README)
        v=A["kv_cache_mib"]
        self.assertIn(f"from {v['REF']} MiB to {v['VQ4']} MiB at 4 bits and {v['VQ8']} MiB at 8 bits",README)

    def test_plot_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths=[Path(tmp)/"a.svg",Path(tmp)/"b.svg"]
            for p in paths:
                subprocess.run([sys.executable,"-B",str(ROOT/"scripts/plot_batch_e.py"),"--out",str(p)],check=True)
            self.assertEqual(paths[0].read_bytes(),paths[1].read_bytes())
            self.assertEqual(paths[0].read_bytes(),(ROOT/"docs/assets/batch_e.svg").read_bytes())

if __name__=="__main__":
    unittest.main()
