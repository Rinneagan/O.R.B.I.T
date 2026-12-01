from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Union
import yaml

@dataclass
class ParameterSpec:
    name: str
    type: str  # 'continuous', 'integer', 'categorical'
    bounds: Optional[List[float]] = None
    categories: Optional[List[str]] = None
    units: Optional[str] = None
    
    def validate(self):
        if self.type not in ['continuous', 'integer', 'categorical']:
            raise ValueError(f"Parameter '{self.name}' has invalid type '{self.type}'")
        if self.type in ['continuous', 'integer']:
            if not self.bounds or len(self.bounds) != 2:
                raise ValueError(f"Parameter '{self.name}' requires 2 bounds [min, max]")
            if self.bounds[0] >= self.bounds[1]:
                raise ValueError(f"Parameter '{self.name}' bounds must be ordered strictly min < max")
        if self.type == 'categorical':
            if not self.categories or len(self.categories) < 2:
                raise ValueError(f"Parameter '{self.name}' requires at least 2 categories")

@dataclass
class DerivedFromSpec:
    expression: str
    inputs: List[str]

@dataclass
class ObjectiveSpec:
    name: str
    direction: str  # 'maximize', 'minimize'
    derived_from: Optional[DerivedFromSpec] = None

    def validate(self, param_names: List[str]):
        if self.direction not in ['maximize', 'minimize']:
            raise ValueError(f"Objective '{self.name}' direction must be 'maximize' or 'minimize'")
        # Note: raw inputs for derived_from don't have to be parameters (e.g. initial_turbidity), 
        # so we cannot strictly check that derived_from.inputs are only parameters.
        # But we could check if there are no inputs.
        if self.derived_from and not self.derived_from.inputs:
            raise ValueError(f"Objective '{self.name}' derived_from requires at least one input.")

@dataclass
class ExperimentSpec:
    name: str
    parameters: List[ParameterSpec]
    objectives: List[ObjectiveSpec]
    constraints: List[Any] = field(default_factory=list)
    noise_model: str = "gaussian"
    acquisition: Optional[Dict[str, Any]] = None
    cost_per_trial: float = 100.0
    hours_per_trial: float = 2.0
    budget_limit: Optional[float] = None
    simulator_id: Optional[str] = None

    def validate(self):
        param_names = []
        for p in self.parameters:
            p.validate()
            param_names.append(p.name)
            
        if not self.objectives:
            raise ValueError("Experiment requires at least one objective")
            
        for o in self.objectives:
            o.validate(param_names)
            
        if self.noise_model not in ['gaussian', 'heteroscedastic']:
            raise ValueError(f"Unknown noise_model '{self.noise_model}'")

def load_spec(file_path: str) -> ExperimentSpec:
    with open(file_path, 'r') as f:
        data = yaml.safe_load(f)
        
    exp = data.get('experiment', data)
    if 'name' not in exp:
        raise ValueError("YAML must contain root 'experiment' key or experiment fields")
    
    parameters = []
    for p in exp.get('parameters', []):
        parameters.append(ParameterSpec(**p))
        
    objectives = []
    for o in exp.get('objectives', []):
        derived = o.get('derived_from')
        if derived:
            derived = DerivedFromSpec(**derived)
        objectives.append(ObjectiveSpec(
            name=o['name'],
            direction=o['direction'],
            derived_from=derived
        ))
        
    spec = ExperimentSpec(
        name=exp['name'],
        parameters=parameters,
        objectives=objectives,
        constraints=exp.get('constraints', []),
        noise_model=exp.get('noise_model', 'gaussian'),
        acquisition=exp.get('acquisition', data.get('acquisition')),
        cost_per_trial=float(exp.get('cost_per_trial', 100.0)),
        hours_per_trial=float(exp.get('hours_per_trial', 2.0)),
        budget_limit=float(exp['budget_limit']) if exp.get('budget_limit') is not None else None,
        simulator_id=exp.get('simulator_id'),
    )
    spec.validate()
    return spec

def dump_spec(spec: ExperimentSpec, file_path: str) -> None:
    parameters = []
    for p in spec.parameters:
        p_dict = {'name': p.name, 'type': p.type}
        if p.bounds is not None:
            p_dict['bounds'] = [float(b) for b in p.bounds]
        if p.categories is not None:
            p_dict['categories'] = p.categories
        if p.units is not None:
            p_dict['units'] = p.units
        parameters.append(p_dict)
        
    objectives = []
    for o in spec.objectives:
        o_dict = {'name': o.name, 'direction': o.direction}
        if o.derived_from:
            o_dict['derived_from'] = {
                'expression': o.derived_from.expression,
                'inputs': o.derived_from.inputs
            }
        objectives.append(o_dict)
        
    data = {
        'experiment': {
            'name': spec.name,
            'parameters': parameters,
            'objectives': objectives,
            'noise_model': spec.noise_model,
            'cost_per_trial': float(spec.cost_per_trial),
            'hours_per_trial': float(spec.hours_per_trial),
        }
    }

    if spec.budget_limit is not None:
        data['experiment']['budget_limit'] = float(spec.budget_limit)
    if spec.simulator_id:
        data['experiment']['simulator_id'] = spec.simulator_id
    if spec.constraints:
        data['experiment']['constraints'] = spec.constraints
        
    with open(file_path, 'w') as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False)
