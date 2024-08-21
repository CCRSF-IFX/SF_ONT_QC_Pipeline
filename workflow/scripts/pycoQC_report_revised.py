#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Sun Jun 30 10:47:30 2024

@author: ccrsfifx
"""

import os
import pandas as pd
import json
import re
import glob
import sys

def get_name(htmlname):
    run = htmlname.split("/")[-1].replace(".pycoQC.html", "")
    sample = [s for s in htmlname.split("/") if "Sample" in s]
    sample_run = sample[0].replace("Sample_", "") + "|" + run
    return sample_run

def find_all(substring: str, string: str) -> list:
    return [(m.start(), m.end()) for m in re.finditer(substring, string)]

def extract_data_from_line(line, marker):
    trunc_line = line.split(marker)[0] + marker
    L = find_all('\[', trunc_line)[0][0] + 1
    R = find_all('\]', trunc_line)[-1][0]
    return json.loads(trunc_line[L:R])

def process_html_file(html_filename):
    sample_run = get_name(html_filename)
    sample, run_name = sample_run.split("|")
    
    with open(html_filename, "r") as r:
        lines = r.readlines()
    
    for line in lines:
        if "Run Duration" in line:
            marker_pattern = r'Number of Barcodes"\s*\]}\s*,?\s*"type"\s*:\s*"table"\s*}\s*]'
            match = re.search(marker_pattern, line)
            if match:
                marker = match.group(0)
                run_data = extract_data_from_line(line, marker)
            else:
                print("Please check the pycoQC.html for parsing format")
                exit()
            run_df = pd.DataFrame(run_data['cells']['values']).T
            run_df.columns = run_data['header']['values']
            run_df_melted = run_df.melt(id_vars=['Status'])
            run_df_melted['tag'] = [
                f"{i}_{ii.replace(' Reads', '')}" for i, ii in zip(run_df_melted['variable'], run_df_melted['Status'])
            ]
            run_df_final = run_df_melted[['tag', 'value']]

            # Use this line to control if we need the _Pass columns 
            run_df_final = run_df_final[run_df_final['tag'].str.endswith('_All')]
        
        if "Median Read Length" in line:
            marker_pattern = r'Median PHRED score"\s*\]}\s*,?\s*"type"\s*:\s*"table"\s*}\s*]'
            match = re.search(marker_pattern, line)
            if match:
                marker = match.group(0)
                read_length_data = extract_data_from_line(line, marker)
            else:
                print("Please check the pycoQC.html for parsing format")
                exit()
            read_length_df = pd.DataFrame(read_length_data['cells']['values']).T
            read_length_df.columns = read_length_data['header']['values']
            read_length_df_melted = read_length_df.melt(id_vars=['Status'])
            read_length_df_melted['tag'] = [
                f"{i}_{ii.replace(' Reads', '')}" for i, ii in zip(read_length_df_melted['variable'], read_length_df_melted['Status'])
            ]
            read_length_df_final = read_length_df_melted[['tag', 'value']]

            # Use this line to control if we need the _Pass columns 
            read_length_df_final = read_length_df_final[read_length_df_final['tag'].str.endswith('_All')]
        
        if '[{"labels":' in line and '["barcode' in line:
            barcode_pattern = r'\[\{"labels":\s*\["(.*?)"\],\s*"marker":\{"colors":\['            
            match = re.search(barcode_pattern, line)
            if match:                
                run_name = run_name + "." + match.group(1)
                
    all_df = pd.concat([run_df_final, read_length_df_final], axis=0)
    all_df.index = all_df['tag']
    all_df = all_df[['value']].T
    all_df.insert(0, 'Sample', sample)
    all_df.insert(1, 'run_id', run_name)
    
    return all_df

def main():
    project_path = sys.argv[1]
    pycoqcfiles_run = glob.glob(f"{project_path}/Sample*/20*/*pycoQC.html")
    
    sample_df = pd.DataFrame()
    
    for html_filename in pycoqcfiles_run:
        sample_data = process_html_file(html_filename)
        sample_df = pd.concat([sample_df, sample_data])
    
    sample_df.to_csv("pycoQC_report.tsv", sep="\t", index=False)
    sample_df.to_excel("pycoQC_report.xlsx", sheet_name="pycoQC_report", index=False)    

if __name__ == "__main__":
    main()
