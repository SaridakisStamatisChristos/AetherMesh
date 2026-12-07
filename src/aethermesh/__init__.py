"""Local scientific mesh engineering."""
__version__ = "0.1.0.dev0"
from .registry import doctor, capabilities
from .contracts import Mesh, Group, Field, MeshError
from .projects import Project
from .topology import topology, cell_measures
from .operations import OperationPlan, OperationResult, execute
from .domains import DomainSpec
from .generate import generate
from .quality import quality
from .validate import validate
from .refine import refine
from .repair import repair_preview, apply_preview, smooth
