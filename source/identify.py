# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
from pathlib import Path
import subprocess
SYNTH = r'C:\github\synth\target-prod\debug\synth.exe'
for ontology, name in [
    ('FMA/fma','Foramen ovale of heart'),('FMA/fma','Ductus arteriosus'),
    ('FMA/fma','Ductus venosus'),('uberon/uberon','foramen ovale of heart'),
    ('uberon/uberon','ductus arteriosus'),('uberon/uberon','ductus venosus'),
    ('uberon/uberon','foramen ovale'),
]:
    result = subprocess.run([SYNTH,'sparql','--vault',f'C:/github/ontology/biomedical/{ontology}.q42','--query',f'SELECT ?s WHERE {{ ?s <http://www.w3.org/2000/01/rdf-schema#label> "{name}" }}','--format','json','--limit','15'],capture_output=True,text=True,encoding='utf-8')
    print(ontology,name,result.stdout.strip(),result.stderr.strip(),flush=True)
