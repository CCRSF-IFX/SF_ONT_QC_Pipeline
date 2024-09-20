import json
import pandas as pd

# Load config_stats.json file
config_stats_path = '/mnt/ccrsf-static/nanopore/AlexClark_CS036883_ONT-2SCell_053024/Analysis1/AlexClark_CS036883_ONT-2SCell_053024/Sample_AC_1/AC_1/config_stats.json'

with open(config_stats_path, 'r') as json_file:
    config_stats = json.load(json_file)

# Calculate full length reads and percentage
full_length_reads = config_stats["full_length"]
total_reads = config_stats["reads"]
pct_full_length_reads = (full_length_reads / total_reads) * 100

# Load the read_tags.tsv file
read_tags_df = pd.read_csv('/mnt/ccrsf-static/nanopore/AlexClark_CS036883_ONT-2SCell_053024/Analysis1/AlexClark_CS036883_ONT-2SCell_053024/Sample_AC_1/AC_1/AC_1_read_tags.tsv', sep='\t')

# Calculate Cell specific reads
cell_specific_reads = read_tags_df[
    (read_tags_df['corrected_barcode'].notna()) &
    (read_tags_df['corrected_umi'].notna())
].shape[0]

# Calculate Pct cell specific reads
pct_cell_specific_reads = (cell_specific_reads / total_reads) * 100

# Estimate number of cells
estimated_number_of_cells = read_tags_df['corrected_barcode'].nunique()

# Calculate Mean Reads per Cell
mean_reads_per_cell = cell_specific_reads / estimated_number_of_cells

# Calculate Cell specific reads Mapped to Genome (with chr, start, and end)
cell_specific_reads_mapped_to_genome = read_tags_df[
    (read_tags_df['corrected_barcode'].notna()) &
    (read_tags_df['corrected_umi'].notna()) &
    (read_tags_df['chr'].notna()) &
    (read_tags_df['start'].notna()) &
    (read_tags_df['end'].notna())
].shape[0]

# Group by corrected_barcode and calculate the number of unique genes per cell
genes_per_cell = read_tags_df[read_tags_df['gene'] != '-'].groupby('corrected_barcode')['gene'].nunique()

# Calculate Median Genes per Cell
median_genes_per_cell = genes_per_cell.median()

# Calculate Mean Genes per Cell
mean_genes_per_cell = genes_per_cell.mean()

# Calculate Total Genes Detected
total_genes_detected = read_tags_df[read_tags_df['gene'] != '-']['gene'].nunique()

total_transcripts_detected = read_tags_df[read_tags_df['transcript'] != '-']['transcript'].nunique()

# Display results
print(f"Full length reads: {full_length_reads}")
print(f"Pct full length reads: {pct_full_length_reads:.2f}%")
print(f"Cell specific reads: {cell_specific_reads}")
print(f"Pct cell specific reads: {pct_cell_specific_reads:.2f}%")
print(f"Estimated Number of Cells: {estimated_number_of_cells}")
print(f"Mean Reads per Cell: {mean_reads_per_cell:.2f}")
print(f"Cell specific reads Mapped to Genome: {cell_specific_reads_mapped_to_genome}")
print(f"Total Genes Detected: {total_genes_detected}")
print(f"Total Transcripts Detected: {total_transcripts_detected}")
print(f"Median Genes per Cell: {median_genes_per_cell}")
print(f"Mean Genes per Cell: {mean_genes_per_cell:.2f}")

from bs4 import BeautifulSoup

# Load the HTML file
html_file_path = '/mnt/ccrsf-static/nanopore/AlexClark_CS036883_ONT-2SCell_053024/Analysis1/AlexClark_CS036883_ONT-2SCell_053024/Sample_AC_1/AC_1_wf-single-cell-report.html'

with open(html_file_path, 'r', encoding='utf-8') as file:
    html_content = file.read()

# Parse the HTML content with BeautifulSoup
soup = BeautifulSoup(html_content, 'html.parser')

# Find the section containing the "Single cell sample summary" text
section = soup.find_all('section')#, string=lambda text: text and "Single cell sample summary" in text)

# If the section is found, proceed to extract the table data
for sec in section:
    # Locate the table within the identified section
    if "Single cell sample summary" in str(sec):
        table = sec.find('table')
        
        if table:
            rows = table.find('tbody').find_all('tr')

            # Prepare to store the extracted data
            data = []

            # Loop through the rows and extract the relevant data
            for row in rows:
                columns = row.find_all('td')
                sample_id = row.find('th').text.strip()
                reads = columns[0].text.strip()
                cells = columns[1].text.strip()
                genes = columns[2].text.strip()
                transcripts = columns[3].text.strip()
                
                # Append to the data list
                data.append({
                    'Sample ID': sample_id,
                    'Reads': reads,
                    'Cells': cells,
                    'Genes': genes,
                    'Transcripts': transcripts
                })

            # Display the extracted data
            for entry in data:
                print(entry)
