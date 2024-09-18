#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Jun 30 10:47:30 2024

Refactored script to process NanoStats files and generate QC reports.
"""

import os
import pandas as pd
import glob
from sys import argv

def get_project_path(analysis_path):
    return os.path.abspath(analysis_path)

def get_nanofiles(project_path):
    return [x for x in glob.glob(project_path + "/Sample*/nanoplot/*_NanoStats.txt")]

def get_run_nanofiles(project_path):
    return [x for x in glob.glob(project_path + "/Sample*/20*/nanoplot/*_NanoStats.txt")]

def get_namefiles(nanofiles):
    return [os.path.basename(x.replace("_NanoStats.txt", "")) for x in nanofiles]

def get_run_namefiles(project_path):
    namefiles_run = []
    for x in glob.glob(project_path + "/Sample*/20*/nanoplot/*_NanoStats.txt"):
        run = x.split("/")[-1].replace("_NanoStats.txt", "")
        sample = [s for s in x.split("/") if "Sample" in s]
        sample_run = sample[0].replace("Sample_", "") + "|" + run
        namefiles_run.append(sample_run)
    return namefiles_run

def get_samplefiles(nanofiles):
    return [x.split("/")[-1].replace("_NanoStats.txt", "").replace("Sample_", "") for x in nanofiles]

def app_files(files, samplenames):
    data = {}
    for file, name in zip(files, samplenames):
        df = pd.read_csv(file, sep=':', index_col=0, nrows=8)
        df = df.drop(index="STDEV read length")
        df.columns = ['Stats']
        lines = df['Stats'].tolist()
        cleaned_lines = [x.replace(" ", "").replace(",", "") for x in lines]
        data[name] = cleaned_lines
    return data

def write_qc_file(filename, header, data):
    with open(filename, 'w') as f:
        f.write("Samples," + header + "\n")
        for k, v in sorted(data.items()):
            strF = ",".join(map(str, v))
            f.write(f"{k},{strF}\n")

def main():
    analysis_path = argv[1]
    run_qc_file = argv[2]
    sample_qc_file = argv[3]

    project_path = get_project_path(analysis_path)

    nanofiles = get_nanofiles(project_path)
    nanofiles_run = get_run_nanofiles(project_path)

    namefiles = get_namefiles(nanofiles)
    namefiles_run = get_run_namefiles(project_path)

    samplefiles = get_samplefiles(nanofiles)

    df1 = pd.read_csv(nanofiles_run[0], sep=':', index_col=0, nrows=8)
    df1 = df1.drop(index="STDEV read length")
    header = ",".join([x.replace(":", "") for x in df1.index.tolist()])

    run_data = app_files(nanofiles_run, namefiles_run)
    write_qc_file(run_qc_file, header, run_data)

    sample_data = app_files(nanofiles, samplefiles)
    write_qc_file(sample_qc_file, header, sample_data)

if __name__ == "__main__":
    main()
