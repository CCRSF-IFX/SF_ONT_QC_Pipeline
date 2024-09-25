#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Aug  9 09:49:14 2024

@author: ccrsfifx
"""

import os
import sys
import time
import pandas as pd
from docx import Document
from docx.shared import Inches
import matplotlib.pyplot as plt
import argparse
import glob

# Global variables for command-line arguments
parser = argparse.ArgumentParser(description='Provide necessary file paths.')
parser.add_argument('-m', '--meta_file', type=str, required=True, help="Path to the metadata file.")
parser.add_argument('-p', '--pycoqc_file', type=str, required=True, help="Path to the pycoQC file.")
parser.add_argument('-r', '--nanoplot_file', type=str, required=True, help="Path to the NanoPlot file.")
parser.add_argument('-s', '--summary_file', type=str, required=True, help="Path to the summary file.")
parser.add_argument('-o', '--output_doc', type=str, required=True, help="Path to the output Word document.")
parser.add_argument('-x', '--output_excel', type=str, required=True, help="Path to the output Excel file.")
parser.add_argument('-e', '--output_email', type=str, required=True, help="Path to the output email document.")
args = parser.parse_args()

docfile = '/mnt/ccrsf-ifx/Software/scripts/lib/wordreporttemp/nanopore_20220928.docx'
email_docfile = '/mnt/ccrsf-ifx/Software/scripts/lib/wordreporttemp/nanopore_email_20220928.docx'

def replace_string(doc, target, replacement):
    """Replace occurrences of a string in a Word document."""
    for paragraph in doc.paragraphs:
        if target in paragraph.text:
            for run in paragraph.runs:
                if target in run.text:
                    run.text = run.text.replace(target, replacement)
    return True

def load_configuration():
    """Load configuration settings from the analysis folder."""
    analysis_dir = os.path.join(os.getcwd())
    sys.path.insert(0, analysis_dir)

    try:
        import config
        return config.rawdata, config.project_name, config.sample_name, config.reference
    except ImportError as e:
        raise ImportError(f"Failed to import config module from {analysis_dir}: {e}")
    finally:
        sys.path.pop(0)

def read_sample_files():
    """Read sample files from the current directory."""
    sample_files = [csv_file for csv_file in os.listdir(os.getcwd()) if csv_file.endswith(".library.csv")]
    run_total = []
    samplerun = []
    samplepath = {}

    for library_file in sample_files:
        with open(library_file, 'r') as file:
            for line in file.readlines():
                if not line.startswith("Sample_ID,Sample,run,path"):
                    sample_now, run_now, path = line.rstrip().split(",")[1:4]
                    sample_run_now = f"{sample_now}|{run_now}"
                    run_total.append(run_now)
                    samplerun.append(sample_run_now)
                    samplepath[sample_run_now] = path

    return samplerun, samplepath, run_total

def extract_run_information(samplerun, samplepath):
    """Extract run information from sample paths."""
    instrument_type = []
    library_kit = []
    flowcell_type = []
    flowcell = []
    sampleid = []

    for sample_run in samplerun:
        sample, run = sample_run.split("|")
        sampleid.append(sample)
        final_summary_file = glob.glob(f"{samplepath[sample_run]}/final_summary_*")[0]

        with open(final_summary_file) as file:
            data = {k: v for k, v in [line.rstrip().split("=") for line in file.readlines()]}

        instrument_name = data["instrument"]
        instrument_type.append(f"{'GridION' if instrument_name.startswith('G') else 'P2 Solo' if instrument_name.startswith('P2S') else 'PromethION'}: {instrument_name}")

        flowcell.append(f"{sample}: {data.get('flow_cell_id', 'NA')}")
        protocol = data.get("protocol", "NA")
        library_kit.append(":".join(protocol.split(":")[2:]))
        flowcell_type.append(protocol.split(":")[1])

    return {
        "instrument_type": "\n".join(set(instrument_type)),
        "library_kit": "\n".join(set(library_kit)),
        "flowcell_type": "\n".join(set(flowcell_type)),
        "flowcell": "\n".join(set(flowcell)),
        "sampleid": "\n".join(set(sampleid)),
        "sample_count": len(set(sampleid))
    }

def read_metadata(meta_file):
    """Read metadata from a CSV file."""
    metadata_df = pd.read_csv(meta_file)
    sample_count = len(set(metadata_df['Sample name'].tolist()))
    date = time.strftime("%x")
    return metadata_df, sample_count, date

def process_summary_file(summary_file):
    """Process the summary CSV file."""
    df = pd.read_csv(summary_file)
    mean_read_length = f"{round(df['Mean read length'].min()/1000, 2)} - {round(df['Mean read length'].max()/1000, 2)}"
    number_of_reads = f"{round(df['Number of reads'].min()/1000000, 2)} - {round(df['Number of reads'].max()/1000000, 2)}"
    read_length_n50 = f"{round(df['Read length N50'].min()/1000, 0)} - {round(df['Read length N50'].max()/1000, 0)}"
    read_quality = f"{round(df['Median read quality'].min(),2)} - {round(df['Median read quality'].max(),2)}"
    return mean_read_length, number_of_reads, read_length_n50, read_quality

def update_document_with_run_info(doc_file, meta_info, run_info, qc_metrics, sample_count, date, project_name, reference):
    """Update Word document with run information."""
    doc = Document(docfile)
    replace_string(doc, "{PI}", meta_info['pi'])
    replace_string(doc, "{LC}", meta_info['lc'])
    replace_string(doc, "{BC}", meta_info['bc'])
    replace_string(doc, "{NAS}", meta_info['nas'])
    replace_string(doc, "{STIP}", str(sample_count))
    replace_string(doc, "{SITR}", str(meta_info['sampleInMeta']))
    replace_string(doc, "{DATE}", date)
    replace_string(doc, "{App}", f"{sample_count} {meta_info['app']}")
    replace_string(doc, "{PT}", project_name)
    replace_string(doc, "{INST}", run_info['instrument_type'])
    replace_string(doc, "{PTL}", run_info['library_kit'])
    replace_string(doc, "{SY}", run_info['flowcell_type'])
    replace_string(doc, "{REN}", qc_metrics['number_of_reads'])
    replace_string(doc, "{MQL}", qc_metrics['read_quality'])

    # Update table
    table1 = doc.tables[0]
    table1.cell(0, 1).text = run_info['flowcell']
    table1.cell(1, 1).text = run_info['instrument_type']
    table1.cell(2, 1).text = meta_info['app']
    table1.cell(3, 1).text = f"{qc_metrics['mean_read_length']} kb\n{qc_metrics['read_length_n50']}kb"
    table1.cell(0, 3).text = run_info['library_kit']
    table1.cell(1, 3).text = run_info['flowcell_type']
    table1.cell(2, 3).text = "1 per flowcell"
    table1.cell(3, 3).text = reference

    doc.save(doc_file)

def update_email_document(email_doc_file, meta_info, run_info, qc_metrics, sample_count, project_name):
    """Update the email Word document with run information."""
    doc = Document(email_docfile)
    replace_string(doc, "{PI}", meta_info['pi'])
    replace_string(doc, "{NAS}", meta_info['nas'])
    replace_string(doc, "{App}", f"{sample_count} {meta_info['app']}")
    replace_string(doc, "{PT}", project_name)
    replace_string(doc, "{FC}", run_info['flowcell'])
    replace_string(doc, "{SAMPLE}", run_info['sampleid'])
    replace_string(doc, "{INST}", run_info['instrument_type'])
    replace_string(doc, "{PTL}", run_info['library_kit'])
    replace_string(doc, "{SY}", run_info['flowcell_type'])
    replace_string(doc, "{REN}", qc_metrics['number_of_reads'])
    replace_string(doc, "{MQL}", qc_metrics['read_quality'])

    doc.save(email_doc_file)

def write_excel_report(excel_file, meta_file, pycoqc_file, nanoplot_file, summary_file):
    """Write data into an Excel report."""
    df_meta = pd.read_csv(meta_file, sep=",")
    df_pycoqc = pd.read_csv(pycoqc_file, sep="\t")
    df_summary = pd.read_csv(summary_file, sep=",")
    df_nanoplot = pd.read_csv(nanoplot_file, sep=",")

    df_labqc = df_meta[['Experiment name', 'Sample name', 'Load_Number', 'Run_ID', 'NAS request', 'Sequencing kit',
                        'Application', 'Seq kit ID', 'Input amount (ng)', 'Flowcell ID', 'FC product code',
                        '# Active pores (FC QC)', '# Active pores (beginning of run)', 'Run duration (hrs)',
                        '# Active pores (end of run)']]

    with pd.ExcelWriter(excel_file) as writer:
        # Summary sheet
        df_summary.to_excel(writer, sheet_name="summary", index=False)
        format_excel_sheet(writer, "summary", df_summary)

        # NanoPlot sheet
        df_nanoplot.to_excel(writer, sheet_name="nanoplot_report", index=False)
        format_excel_sheet(writer, "nanoplot_report", df_nanoplot)

        # PycoQC sheet
        df_pycoqc.to_excel(writer, sheet_name="pycoQC_report", index=False)
        format_excel_sheet(writer, "pycoQC_report", df_pycoqc)

        # LabQC sheet
        df_labqc.to_excel(writer, sheet_name="LabQC", index=False)
        format_excel_sheet(writer, "LabQC", df_labqc)

def format_excel_sheet(writer, sheet_name, df):
    """Apply formatting to an Excel sheet."""
    workbook = writer.book
    worksheet = writer.sheets[sheet_name]
    header_format = workbook.add_format({'text_wrap': True, 'bold': True, 'align': 'center'})

    format1 = workbook.add_format({'num_format': '#,##0', 'align': 'center'})
    format2 = workbook.add_format({'num_format': '0.00', 'align': 'center'})
    format3 = workbook.add_format({'num_format': '0', 'align': 'center'})

    worksheet.set_column("F:H", None, format1)
    worksheet.set_column("B:E", None, format2)
    worksheet.set_column("D:D", None, format3)
    worksheet.set_column("H:H", 15)
    worksheet.set_column("A:A", 50 if sheet_name == "nanoplot_report" else 30)
    worksheet.set_column("L:M", None, format1 if sheet_name == "LabQC" else None)
    worksheet.set_column("O:O", None, format1 if sheet_name == "LabQC" else None)

    for col_num, value in enumerate(df.columns.values):
        worksheet.write(0, col_num, value, header_format)

def write_qc_metrics_per_flowcell(df_summary, df_meta, project_name, sampleid, report_folder):
    """Write processed QC metrics per flowcell to the tracking sheet."""
    master_flowcell = os.path.join(report_folder, "processed_ccrsfifx_ONT_perFlowcell.csv")
    
    with open(master_flowcell, 'r') as ck:
        ckk = ck.read()

    find = 0
    df_perSample = df_summary.copy()
    df_perSample["Sample name"] = df_perSample["Samples"]
    df_perSample.insert(0, "Experiment name", project_name)

    # Process metadata
    df_meta['Est. bases (GB)'] = pd.to_numeric(df_meta['Est. bases (GB)'].astype(str).str.replace(' ', ''))
    df_meta_sample = df_meta.copy()

    df_meta_sample_sum = df_meta_sample.groupby(['Experiment name', 'Sample name']).agg({
        '# reads (million)': 'sum',
        'Est. bases (GB)': 'sum',
        'Load_Number': 'max'
    }).reset_index()

    columns_to_drop = ['Load_Number', '# reads (million)', 'Est. bases (GB)']
    df_meta_sample = df_meta_sample.drop(columns=columns_to_drop, axis=1)
    df_meta_dedup = df_meta_sample.drop_duplicates(subset=['Experiment name', 'Sample name'])

    df_meta_dedup_merge = pd.merge(df_meta_dedup, df_meta_sample_sum, on=['Experiment name', 'Sample name'], how='inner')

    new_order = ['Experiment name', 'Sample name', '# reads (million)', 'Est. bases (GB)', 'Load_Number', 'Run_ID', 'NAS request',
                 'Principale Investigator', 'Lab contact', 'Bioinformatis contact', 'Sequencing kit', 'Run start date', 'Application',
                 'Seq kit ID', 'Input amount (ng)', 'Flowcell ID', 'FC product code', '# Active pores (FC QC)', 
                 '# Active pores (beginning of run)', 'Run duration (hrs)', 'Run end date', '# Active pores (end of run)', 
                 'Base called Gb', 'Run report (link)', 'Note', 'Comment']

    missing_columns = [col for col in new_order if col not in df_meta_dedup_merge.columns]

    if missing_columns:
        print(f"Warning: The following columns are missing from df_meta_dedup_merge: {missing_columns}")
        for col in missing_columns:
            df_meta_dedup_merge[col] = pd.NA

    df_meta_dedup_merge2 = df_meta_dedup_merge[new_order]
    merged_df = pd.merge(df_perSample, df_meta_dedup_merge2, on=['Experiment name', 'Sample name'], how='inner')

    # Check if project name or sample id already exist
    if project_name in ckk:
        for s in sampleid:
            if f"{project_name},{s}" in ckk:
                find = 1
            else:
                find = 0
    else:
        find = 0

    if find == 0:
        with open(master_flowcell, 'a') as f:
            f.write('\n')
        merged_df.to_csv(master_flowcell, index=False, mode='a', header=False)

def write_qc_metrics_per_load(df_nanoplot, df_meta, project_name, sampleid, report_folder):
    """Write processed QC metrics per load to the tracking sheet."""
    master_load = os.path.join(report_folder, "processed_ccrsfifx_ONT_perLoad.csv")

    with open(master_load, 'r') as cl:
        clk = cl.read()

    find = 0
    df_perLoad = df_nanoplot.copy()
    df_perLoad.insert(0, "Experiment name", project_name)

    df_meta_new = df_meta.copy()
    df_meta_new['Samples'] = df_meta_new['Sample name'] + "|" + df_meta_new['Run_ID']

    merged_df_load = pd.merge(df_perLoad, df_meta_new, on=['Experiment name', 'Samples'], how='inner')

    # Check if project name or sample id already exist
    if project_name in clk:
        for s in sampleid:
            if f"{project_name},{s}" in clk:
                find = 1
            else:
                find = 0
    else:
        find = 0

    if find == 0:
        with open(master_load, 'a') as f:
            f.write('\n')
        merged_df_load.to_csv(master_load, index=False, mode='a', header=False)

def main():
    # Keep the good practices
    meta_file = args.meta_file
    summary_file = args.summary_file
    output_excel = args.output_excel
    pycoqc_file = args.pycoqc_file
    nanoplot_file = args.nanoplot_file  
    output_doc = args.output_doc
    output_email = args.output_email
    # meta_file = "/mnt/ccrsf-static/nanopore/LuigiFerrucci_CS035919_ONT-76cDNA_013024/Analysis5/LuigiFerrucci_CS035919_ONT-76cDNA_013024.metadata.txt"
    # summary_file = "summary_nanoplot.csv"
    # output_excel = "/mnt/ccrsf-static/nanopore/LuigiFerrucci_CS035919_ONT-76cDNA_013024/Analysis5/LuigiFerrucci_CS035919_ONT-76cDNA_013024.xlsx"
    # pycoqc_file = "pycoQC_report.tsv"
    # nanoplot_file = "reads_report.csv"  
    # output_doc = "/mnt/ccrsf-static/nanopore/LuigiFerrucci_CS035919_ONT-76cDNA_013024/Analysis5/LuigiFerrucci_CS035919_ONT-76cDNA_013024.docx"
    # output_email = "/mnt/ccrsf-static/nanopore/LuigiFerrucci_CS035919_ONT-76cDNA_013024/Analysis5/LuigiFerrucci_CS035919_ONT-76cDNA_013024_email.docx"

    rawdata, project_name, library, reference = load_configuration()

    samplerun, samplepath, run_total = read_sample_files()
    run_info = extract_run_information(samplerun, samplepath)

    meta_info = {"pi": "", "lc": "", "bc": "", "app": "", "nas": "", "sampleInMeta": 0}
    if os.path.exists(meta_file):
        metadata_df, sampleInMeta, date = read_metadata(meta_file)
        meta_info.update({
            "pi": metadata_df.iloc[0].get('Principale Investigator', ''),
            "lc": metadata_df.iloc[0].get('Lab contact', ''),
            "bc": metadata_df.iloc[0].get('Bioinformatis contact', ''),
            "app": metadata_df.iloc[0].get('Application', ''),
            "nas": metadata_df.iloc[0].get('NAS request', ''),
            "sampleInMeta": sampleInMeta
        })
    else:
        date = time.strftime("%x")

    df_summary = pd.read_csv(summary_file)
    df_nanoplot = pd.read_csv(nanoplot_file)
    
    mean_read_length, number_of_reads, read_length_n50, read_quality = process_summary_file(summary_file)
    qc_metrics = {
        "mean_read_length": mean_read_length,
        "number_of_reads": number_of_reads,
        "read_length_n50": read_length_n50,
        "read_quality": read_quality
    }

    update_document_with_run_info(output_doc, meta_info, run_info, qc_metrics, run_info['sample_count'], date, project_name, reference)
    update_email_document(output_email, meta_info, run_info, qc_metrics, run_info['sample_count'], project_name)
    write_excel_report(output_excel, meta_file, pycoqc_file, nanoplot_file, summary_file)

    # Call functions for tracking sheets
    #report_folder = "/mnt/ccrsf-ifx/Report_archive/report_archive_ont"
    #write_qc_metrics_per_flowcell(df_summary, metadata_df, project_name, run_info['sampleid'], report_folder)
    #write_qc_metrics_per_load(df_nanoplot, metadata_df, project_name, run_info['sampleid'], report_folder)

if __name__ == "__main__":
    main()
