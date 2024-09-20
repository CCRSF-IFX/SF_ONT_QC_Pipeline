import json
import os
import pandas as pd
from bs4 import BeautifulSoup

def load_config_stats(config_stats_path):
    with open(config_stats_path, 'r') as json_file:
        return json.load(json_file)

def parse_html_report(html_file_path):
    with open(html_file_path, 'r', encoding='utf-8') as file:
        html_content = file.read()

    soup = BeautifulSoup(html_content, 'html.parser')
    section = soup.find_all('section')

    for sec in section:
        if "Single cell sample summary" in str(sec):
            table = sec.find('table')
            if table:
                rows = table.find('tbody').find_all('tr')
                for row in rows:
                    columns = row.find_all('td')
                    sample_id = row.find('th').text.strip()
                    reads = columns[0].text.strip()
                    cells = columns[1].text.strip()
                    genes = columns[2].text.strip()
                    transcripts = columns[3].text.strip()
                return genes, transcripts
    return None, None

def process_sample(sample, analysis_folder):
    config_stats_path = f'{analysis_folder}/Sample_{sample}/{sample}/config_stats.json'
    config_stats = load_config_stats(config_stats_path)

    full_length_reads = config_stats["full_length"]
    total_reads = config_stats["reads"]
    pct_full_length_reads = (full_length_reads / total_reads) * 100

    read_tags_file = f'{analysis_folder}/Sample_{sample}/{sample}/read_tags.tsv'
    read_tags_df = pd.read_csv(read_tags_file, sep='\t')

    cell_specific_reads = read_tags_df[
        (read_tags_df['corrected_barcode'].notna()) &
        (read_tags_df['corrected_umi'].notna())
    ].shape[0]

    pct_cell_specific_reads = (cell_specific_reads / full_length_reads) * 100
    estimated_number_of_cells = read_tags_df['corrected_barcode'].nunique()
    mean_reads_per_cell = cell_specific_reads / estimated_number_of_cells

    cell_specific_reads_mapped_to_genome = read_tags_df[
        (read_tags_df['corrected_barcode'].notna()) &
        (read_tags_df['corrected_umi'].notna()) &
        (read_tags_df['chr'].notna()) &
        (read_tags_df['start'].notna()) &
        (read_tags_df['end'].notna())
    ].shape[0]

    genes_per_cell = read_tags_df[read_tags_df['gene'] != '-'].groupby('corrected_barcode')['gene'].nunique()
    median_genes_per_cell = genes_per_cell.median()
    mean_genes_per_cell = genes_per_cell.mean()

    html_file_path = f'{analysis_folder}/Sample_{sample}/wf-single-cell-report.html'
    total_genes_detected, total_transcripts_detected = parse_html_report(html_file_path)

    return {
        'Sample': sample,
        'Full length reads': full_length_reads,
        'Pct full length reads': pct_full_length_reads,
        'Cell specific reads': cell_specific_reads,
        'Pct cell specific reads': pct_cell_specific_reads,
        'Estimated Number of Cells': estimated_number_of_cells,
        'Mean Reads per Cell': mean_reads_per_cell,
        'Cell specific reads Mapped to Genome': cell_specific_reads_mapped_to_genome,
        'Median Genes per Cell': median_genes_per_cell,
        'Mean Genes per Cell': mean_genes_per_cell,
        'Total Genes Detected': total_genes_detected,
        'Total Transcripts Detected': total_transcripts_detected
    }

def main(analysis_folder, output_csv):
    samples = [
        csv.split(".library.csv")[0]
        for csv in os.listdir(analysis_folder)
        if csv.endswith(".library.csv")
    ]

    results = []
    for sample in samples:
        sample_data = process_sample(sample, analysis_folder)
        results.append(sample_data)

    df = pd.DataFrame(results)
    df.to_csv(f'{analysis_folder}/{output_csv}', index=False)
    print(f'Results have been saved to {output_csv}')

if __name__ == "__main__":
    analysis_folder = '/mnt/ccrsf-static/nanopore/RobertKreitman_CS036272_ONT-6SCell_082324/Analysis0/RobertKreitman_CS036272_ONT-6SCell_082324'
    output_csv = 'summary_results.csv'
    main(analysis_folder, output_csv)
