#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Thu Jul 18 14:54:05 2024

@author: ccrsfifx
"""

import os
import sys
import pysam
import re

template = """
instrument={PM}
position=NA
flow_cell_id={PU}
sample_id={SM}
protocol_group_id=LuigiFerrucci_CS035919_ONT-76cDNA_013024
protocol=sequencing/sequencing_PRO114_DNA_e8_2_400K:FLO-PRO114M:SQK-PCB114-24:400
protocol_run_id=9ef624ad-b12f-46af-a0d1-5089299fd224
acquisition_run_id={runid}
started={DT}
acquisition_stopped=0
processing_stopped=0
basecalling_enabled=1
sequencing_summary_file=sequencing_summary.txt
fast5_files_in_final_dest=0
fast5_files_in_fallback=0
pod5_files_in_final_dest=100
pod5_files_in_fallback=0
fastq_files_in_final_dest=9924
fastq_files_in_fallback=0
bam_files_in_final_dest=0
bam_files_in_fallback=0
"""

def extract_tag_value(tag, bam_header, separator=":"):
    pattern = re.compile(rf"{tag}{separator}(\S+)")
    match = pattern.search(bam_header)
    if match:
        return match.group(1)
    return ""

def process_bam_file(bam_file_path):
    try:
        with pysam.AlignmentFile(bam_file_path, "rb", check_sq=False) as bam_file:
            bam_header = bam_file.text

        instrument = extract_tag_value("PM", bam_header)
        flow_cell_id = extract_tag_value("PU", bam_header)
        sample_id = extract_tag_value("SM", bam_header)
        acquisition_run_id = extract_tag_value("runid", bam_header, separator="=")
        started = extract_tag_value("DT", bam_header)

        filled_template = template.format(
            PM=instrument,
            PU=flow_cell_id,
            SM=sample_id,
            runid=acquisition_run_id,
            DT=started
        )
        
        return filled_template
    except Exception as e:
        print(f"Error processing {bam_file_path}: {e}")
        return None

def find_and_process_bam_files(root_dir):
    for dirpath, _, filenames in os.walk(root_dir):
        for filename in filenames:
            if filename == "basecall.bam":
                bam_file_path = os.path.join(dirpath, filename)
                print(f"Processing {bam_file_path}")
                filled_template = process_bam_file(bam_file_path)
                if filled_template:
                    output_file_path = os.path.join(dirpath, "final_summary.txt")
                    with open(output_file_path, 'w') as out_file:
                        out_file.write(filled_template.strip())
                        out_file.write("\n")


root_directory = sys.argv[1]
#root_directory = "/mnt/ccrsf-raw/nanopore/in/LuigiFerrucci_CS035919_ONT-76cDNA_013024"

find_and_process_bam_files(root_directory)
