"""Small offline checks of the public reader using only disposable copies.

The original measurement index and trajectory files are never modified.
"""
from contextlib import redirect_stdout
import csv
import io
from pathlib import Path
import shutil
import tempfile
import unittest

import numpy as np
import verify as v


class Integrity(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work=Path(self.temp.name)
        self.index=self.work/"measurements.csv"
        shutil.copyfile(v.ROOT/"measurements.csv",self.index)
        shutil.copytree(v.ROOT/"fields",self.work/"fields")
        (self.work/"runs").mkdir()
        self.sample=self.work/"runs/warp-21.npz"
        shutil.copyfile(v.ROOT/"runs"/self.sample.name,self.sample)

    def test_single_point_edit(self):
        with np.load(self.sample,allow_pickle=False) as data:
            arrays=dict(data)
        x=arrays["pos"][130,0]
        arrays["pos"][130,0]=np.nextafter(x,np.inf)
        np.savez(self.sample,**arrays)
        with self.assertRaisesRegex(ValueError,"pos_sha256_le"):
            v.verify(self.work,"primary-warp-21")

    def test_changed_activity(self):
        file=self.work/"fields/milano_grid_corrected.npy"
        a=np.load(file,allow_pickle=False)
        np.save(file,2*a)
        with self.assertRaisesRegex(ValueError,"activity"):
            v.target(self.work)

    def test_changed_diagnostic(self):
        file=self.work/"fields/unmasked.npy"
        a=np.load(file,allow_pickle=False)
        p=np.load(self.work/"fields/target.npy",allow_pickle=False)
        # Swapping two removed cells leaves the primary PMF unchanged.
        i,j=np.flatnonzero(p==0)[:2]
        a.flat[i],a.flat[j]=a.flat[j],a.flat[i]
        np.save(file,a)
        with self.assertRaisesRegex(ValueError,"unmasked field"):
            v.target(self.work)

    def test_index_errors(self):
        original=self.index.read_text().splitlines()
        self.index.write_text("\n".join(original+[original[1]])+"\n")
        with self.assertRaisesRegex(ValueError,"distinct"):
            v.verify(self.work,"primary-warp-21")
        header=original[0].split(",")
        values=original[2].split(",")
        self.assertEqual(values[0],"primary-warp-21")
        values[header.index("inside")]="0"
        original[2]=",".join(values)
        self.index.write_text("\n".join(original)+"\n")
        with self.assertRaisesRegex(ValueError,"inside"):
            v.verify(self.work,"primary-warp-21")

    def test_csv_round_trip(self):
        for uid in ("primary-warp-21","primary-cfm-42","diagnostic-warp-63","fresh-cfm-21-1001"):
            with self.subTest(uid=uid):
                file=self.work/(uid+".csv")
                with redirect_stdout(io.StringIO()):
                    row,=v.verify(v.ROOT,uid,output=file)
                with file.open(newline="") as f:
                    values=np.array([[float(r["x"]),float(r["y"]),int(r["inside_disc"]),int(r["in_square"])]
                                     for r in csv.DictReader(f)])
                self.assertEqual(v.digest(values[:,:2]),row["pos_sha256_le"])
                self.assertEqual(values[:,2].sum(),row["inside"])
                self.assertEqual(values[:,3].sum(),row["histogram_n"])
                with self.assertRaises(FileExistsError):
                    v.export(file,values[:1,:2],1)


if __name__=="__main__":
    unittest.main(verbosity=2)
