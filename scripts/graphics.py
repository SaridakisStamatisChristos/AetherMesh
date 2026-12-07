from pathlib import Path
import sys
from aethermesh import DomainSpec,generate,report
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
report(generate(DomainSpec.polygon([[0,0],[4,0],[4,4],[0,4]],[[[1,1],[1,3],[3,3],[3,1]]])),out/"annulus")
report(generate(DomainSpec.box(1,1,1,2,2,2)),out/"tetra")
