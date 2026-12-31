"""
IFC Analyzer Engine - BIM Structural Interoperability Module
Independent IFC diagnostic engine for TQS, Eberick, Revit, and CYPECAD OpenBIM workflows.
"""

__version__ = "1.0.0"

from ifc_analyzer.reporter.json_reporter import IFCAnalyzerEngine
from ifc_analyzer.models import IFCDiagnosticReport

__all__ = ["IFCAnalyzerEngine", "IFCDiagnosticReport"]
