import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import os
import yaml
from src.orchestration.experiment_manager import ExperimentManager
from src.models.gp import GaussianProcessModel
from src.acquisition.ei import ExpectedImprovement
from src.ui.theme import FONT_SANS, FONT_MONO, COLOR_MUTED, COLOR_ERROR, COLOR_BORDER, COLOR_ACTIVE_BORDER, COLOR_TEXT, COLOR_BG, COLOR_PANEL_BG

# --- Page Configuration ---
st.set_page_config(
    page_title="O.R.B.I.T. | Lab Console",
    layout="wide"
)

# --- Custom Styling for "Restrained Scientific Instrument" Aesthetic ---
st.markdown(f"""
<style>
    body {{ font-family: {FONT_SANS}; color: {COLOR_TEXT}; background-color: {COLOR_BG}; }}
    .stApp {{ background-color: {COLOR_BG}; }}
    div.stTabs [data-baseweb="tab-list"] {{ border-bottom: 1px solid {COLOR_BORDER}; gap: 24px; }}
    div.stTabs [data-baseweb="tab"] {{ font-family: {FONT_SANS}; font-weight: normal; color: {COLOR_MUTED}; }}
    div.stTabs [aria-selected="true"] {{ color: {COLOR_TEXT} !important; border-bottom: 2px solid {COLOR_TEXT} !important; }}
    .metric-container {{
        border: 1px solid {COLOR_BORDER}; 
        margin-bottom: 1rem; background-color: {COLOR_PANEL_BG}; padding: 1rem;
        box-shadow: none; font-family: {FONT_MONO};
    }}
    .metric-value {{ font-size: 2.2rem; font-weight: normal; color: {COLOR_TEXT}; font-family: {FONT_MONO}; }}
    .metric-label {{
        font-size: 0.85rem; color: {COLOR_MUTED}; 
        font-family: {FONT_SANS}; font-weight: normal;
    }}
    .hud-title {{
        font-family: {FONT_SANS}; font-weight: 500; color: {COLOR_TEXT};
        border-bottom: 1px solid {COLOR_BORDER}; padding-bottom: 0.5rem;
        margin-bottom: 1rem; 
    }}
    div[data-testid="stDataFrame"] {{ border: 1px solid {COLOR_BORDER}; font-family: {FONT_SANS}; }}
    
    .target-alert {{
        border: 1px solid {COLOR_BORDER}; 
        padding: 20px; 
        background-color: {COLOR_PANEL_BG}; 
        margin-bottom: 20px;
    }}
    
    /* Primary button restyle (active state) */
    button[kind="primary"] {{
        background-color: transparent !important;
        border: 2px solid {COLOR_ACTIVE_BORDER} !important;
        color: {COLOR_TEXT} !important;
    }}
    button[kind="secondary"] {{
        background-color: transparent !important;
        border: 1px solid {COLOR_BORDER} !important;
        color: {COLOR_TEXT} !important;
    }}
</style>
""", unsafe_allow_html=True)

# --- Sidebar / Experiment Selector ---
available_configs = [f for f in os.listdir('configs') if f.endswith('.yaml') and 'milestone' not in f]

if "builder_mode" not in st.session_state:
    st.session_state.builder_mode = False

st.sidebar.markdown(f"<h3 style='font-family: {FONT_SANS}; font-weight: 500; font-size: 1.1rem; margin-bottom: 10px;'>Protocols</h3>", unsafe_allow_html=True)
def format_config_name(f):
    name = f.replace('.yaml', '').replace('_', ' ')
    return name.capitalize()

if st.sidebar.button("New protocol", use_container_width=True, type="secondary"):
    st.session_state.builder_mode = not st.session_state.builder_mode
    st.rerun()

st.sidebar.markdown("---")

if "active_config" not in st.session_state:
    st.session_state.active_config = available_configs[0] if available_configs else None

if st.session_state.active_config not in available_configs and available_configs:
    st.session_state.active_config = available_configs[0]

for config in available_configs:
    col1, col2 = st.sidebar.columns([5, 1])
    with col1:
        is_active = (config == st.session_state.active_config) and not st.session_state.builder_mode
        if st.button(format_config_name(config), key=f"select_{config}", use_container_width=True, type="primary" if is_active else "secondary"):
            st.session_state.active_config = config
            st.session_state.builder_mode = False
            st.rerun()
    with col2:
        if st.button("✕", key=f"del_{config}"):
            yaml_path = os.path.join('configs', config)
            csv_path = os.path.join('results', 'data', config.replace('.yaml', '.csv'))
            if os.path.exists(yaml_path): os.remove(yaml_path)
            if os.path.exists(csv_path): os.remove(csv_path)
            if st.session_state.active_config == config:
                st.session_state.active_config = None
            st.rerun()

if not available_configs and not st.session_state.builder_mode:
    st.session_state.builder_mode = True
    st.rerun()

if st.session_state.builder_mode:
    st.markdown("<h3 class='hud-title'>New protocol</h3>", unsafe_allow_html=True)
    
    with st.form("protocol_builder_form"):
        proto_name = st.text_input("Protocol Name (e.g. malaria_drug_strength)", value="malaria_drug_strength")
        
        st.markdown("#### Parameters")
        default_params = pd.DataFrame({
            "Name": ["Temperature", "pH", "Organism_Count", "Drug_Type"],
            "Type": ["continuous", "continuous", "integer", "categorical"],
            "Min_Bound": [35.0, 0.0, 100.0, None],
            "Max_Bound": [42.0, 14.0, 10000.0, None],
            "Categories (comma-sep)": ["", "", "", "A,B,C"],
            "Units": ["C", "", "cells", ""]
        })
        
        edited_params = st.data_editor(default_params, num_rows="dynamic", use_container_width=True)
        
        st.markdown("#### Objective")
        obj_col1, obj_col2, obj_col3 = st.columns(3)
        with obj_col1:
            obj_name = st.text_input("Objective Name", value="Strength")
        with obj_col2:
            obj_dir = st.selectbox("Direction", ["maximize", "minimize"])
        with obj_col3:
            noise_model = st.selectbox("Noise model", ["gaussian", "heteroscedastic"])
            
        st.markdown("#### Derived expression (optional)")
        derived_expr = st.text_input("Expression (e.g. 'Final - Initial')")
        derived_inputs = st.text_input("Inputs (comma-sep, e.g. 'Final, Initial')")
        
        submitted_proto = st.form_submit_button("Create protocol")
        
        if submitted_proto:
            try:
                from src.schema.experiment_spec import ParameterSpec, ObjectiveSpec, DerivedFromSpec, ExperimentSpec, dump_spec
                
                parsed_params = []
                for _, row in edited_params.iterrows():
                    name = row["Name"]
                    if not name or pd.isna(name):
                        continue
                        
                    p_type = row["Type"]
                    p_kwargs = {"name": str(name).strip(), "type": str(p_type).strip()}
                    
                    if p_type in ['continuous', 'integer']:
                        p_kwargs["bounds"] = [float(row["Min_Bound"]), float(row["Max_Bound"])]
                    elif p_type == 'categorical':
                        cats_str = row["Categories (comma-sep)"]
                        if pd.isna(cats_str):
                            raise ValueError(f"Categories cannot be empty for {name}")
                        cats = [c.strip() for c in str(cats_str).split(",") if c.strip()]
                        p_kwargs["categories"] = cats
                        
                    units = row["Units"]
                    if not pd.isna(units) and str(units).strip():
                        p_kwargs["units"] = str(units).strip()
                        
                    parsed_params.append(ParameterSpec(**p_kwargs))
                    
                derived = None
                if derived_expr and derived_inputs and not pd.isna(derived_expr) and not pd.isna(derived_inputs):
                    inp_list = [i.strip() for i in str(derived_inputs).split(",") if i.strip()]
                    derived = DerivedFromSpec(expression=str(derived_expr).strip(), inputs=inp_list)
                    
                obj_spec = ObjectiveSpec(name=str(obj_name).strip(), direction=str(obj_dir).strip(), derived_from=derived)
                
                new_spec = ExperimentSpec(
                    name=str(proto_name).strip(),
                    parameters=parsed_params,
                    objectives=[obj_spec],
                    noise_model=str(noise_model).strip()
                )
                
                new_spec.validate()
                save_path = f"configs/{new_spec.name}.yaml"
                dump_spec(new_spec, save_path)
                
                st.success(f"Protocol '{new_spec.name}' created.")
                st.session_state.active_config = f"{new_spec.name}.yaml"
                st.session_state.builder_mode = False
                st.rerun()
            except Exception as e:
                st.error(f"Failed to create protocol: {str(e)}")
    st.stop()

if "loaded_config" not in st.session_state or st.session_state.loaded_config != st.session_state.active_config:
    # Session Hygiene: Wipe state and reload manager when config changes
    for key in list(st.session_state.keys()):
        if key not in ['builder_mode', 'active_config', 'loaded_config']:
            del st.session_state[key]
    st.session_state.loaded_config = st.session_state.active_config
    st.session_state.manager = ExperimentManager(st.session_state.active_config)
    st.rerun()

manager = st.session_state.manager
spec = manager.spec
obj_spec = spec.objectives[0]

st.markdown(f"<h1 class='hud-title'>{spec.name.replace('_', ' ').capitalize()}</h1>", unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs(["Data input", "Targeting", "Surrogate model", "Evaluation"])

# --- TAB 1: EXPERIMENT ---
with tab1:
    st.markdown("<h3 class='hud-title'>Data input</h3>", unsafe_allow_html=True)
    
    with st.form("experiment_form"):
        col1, col2 = st.columns(2)
        inputs = {}
        
        with col1:
            for p in spec.parameters:
                label_html = f"{p.name.capitalize()} <span style='color: {COLOR_MUTED}; font-size: 0.85em;'>{p.units}</span>" if p.units else p.name.capitalize()
                st.markdown(f"<div style='font-family: {FONT_SANS}; margin-bottom: 5px; font-weight: normal; font-size: 0.9em;'>{label_html}</div>", unsafe_allow_html=True)
                
                if f"fill_{p.name}" in st.session_state:
                    default_val = st.session_state[f"fill_{p.name}"]
                else:
                    default_val = float(p.bounds[0]) if p.type in ['continuous', 'integer'] else p.categories[0]
                    
                if p.type in ['continuous', 'integer']:
                    inputs[p.name] = st.number_input("", value=float(default_val), min_value=float(p.bounds[0]), max_value=float(p.bounds[1]), label_visibility="collapsed", key=f"ui_{p.name}")
                elif p.type == 'categorical':
                    idx = p.categories.index(default_val) if default_val in p.categories else 0
                    inputs[p.name] = st.selectbox("", p.categories, index=idx, label_visibility="collapsed", key=f"ui_{p.name}")
            
            st.markdown(f"<div style='font-family: {FONT_SANS}; margin-bottom: 5px; font-weight: normal; font-size: 0.9em;'>Status</div>", unsafe_allow_html=True)
            status = st.selectbox("", ["Planned", "Completed", "Failed", "Excluded"], index=1, label_visibility="collapsed")
            inputs['Status'] = status
            
        with col2:
            # Inputs for objectives
            if obj_spec.derived_from:
                for inp in obj_spec.derived_from.inputs:
                    if inp not in inputs:
                        st.markdown(f"<div style='font-family: {FONT_SANS}; margin-bottom: 5px; font-weight: normal; font-size: 0.9em;'>{inp.capitalize()}</div>", unsafe_allow_html=True)
                        inputs[inp] = st.number_input("", value=0.0, label_visibility="collapsed", key=f"ui_{inp}")
            else:
                st.markdown(f"<div style='font-family: {FONT_SANS}; margin-bottom: 5px; font-weight: normal; font-size: 0.9em;'>Observed {obj_spec.name.lower()}</div>", unsafe_allow_html=True)
                inputs[obj_spec.name] = st.number_input("", value=0.0, label_visibility="collapsed", key=f"ui_{obj_spec.name}")
                
                if spec.noise_model == 'heteroscedastic':
                    st.markdown(f"<div style='font-family: {FONT_SANS}; margin-bottom: 5px; font-weight: normal; font-size: 0.9em;'>Observed noise (std dev)</div>", unsafe_allow_html=True)
                    inputs['True_Noise'] = st.number_input("", min_value=0.0, value=1.0, label_visibility="collapsed", key="ui_noise")
                    
            st.markdown(f"<div style='font-family: {FONT_SANS}; margin-bottom: 5px; font-weight: normal; font-size: 0.9em;'>Operator initials</div>", unsafe_allow_html=True)
            operator = st.text_input("", label_visibility="collapsed")
            inputs['Operator'] = operator
            
            st.markdown(f"<div style='font-family: {FONT_SANS}; margin-bottom: 5px; font-weight: normal; font-size: 0.9em;'>Audit notes</div>", unsafe_allow_html=True)
            notes = st.text_area("", label_visibility="collapsed")
            inputs['Notes'] = notes
            
        submitted = st.form_submit_button("Log observation")
        
        if submitted:
            try:
                exp_id = manager.add_experiment(inputs)
                st.success(f"Observation logged: {exp_id}")
                st.rerun()
            except Exception as e:
                st.error(f"Error: {str(e)}")
                
    st.markdown("<h3 class='hud-title'>Observation log</h3>", unsafe_allow_html=True)
    is_unlocked = st.toggle("Edit log", value=False)
    edited_df = st.data_editor(manager.df, use_container_width=True, num_rows="dynamic", key="data_editor", disabled=not is_unlocked)
    
    if not manager.df.equals(edited_df):
        manager.df = edited_df
        manager.df.to_csv(manager.data_file, index=False)
        st.rerun()

# --- TAB 2: RECOMMENDATION ---
with tab2:
    st.markdown("<h3 class='hud-title'>Next experiment</h3>", unsafe_allow_html=True)
    
    if st.button("Run recommendation"):
        with st.spinner("Calculating expected improvement..."):
            try:
                rec = manager.get_recommendation()
                if rec["status"] == "success":
                    st.session_state.last_recommendation = rec["recommendation"]
                    
                    st.markdown(f"""
                    <div class="target-alert">
                        <h4 style="font-family: {FONT_SANS}; margin: 0; font-weight: 500;">Recommended conditions</h4>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    if st.button("Fill form with recommendation"):
                        for p in spec.parameters:
                            st.session_state[f"fill_{p.name}"] = rec['recommendation'][p.name]
                        st.rerun()
                        
                    cols = st.columns(len(spec.parameters) + 1)
                    for i, p in enumerate(spec.parameters):
                        with cols[i]:
                            val = rec['recommendation'][p.name]
                            val_str = f"{val:.2f}" if isinstance(val, float) else str(val)
                            st.markdown(f"""
                            <div class="metric-container">
                                <div class="metric-label">{p.name.capitalize()}</div>
                                <div class="metric-value">{val_str}</div>
                            </div>
                            """, unsafe_allow_html=True)
                            
                    with cols[-1]:
                        st.markdown(f"""
                        <div class="metric-container">
                            <div class="metric-label">Expected improvement</div>
                            <div class="metric-value">{rec['acquisition']['value']:.3f}</div>
                        </div>
                        """, unsafe_allow_html=True)
                        
                    st.markdown(f"<h4 style='font-family: {FONT_SANS}; font-weight: 500; font-size: 1.1rem; margin-top: 20px;'>Prediction</h4>", unsafe_allow_html=True)
                    st.markdown(f"**Mean {obj_spec.name.lower()}:** <span style='font-family: {FONT_MONO};'>{rec['prediction']['mean']:.2f}</span>", unsafe_allow_html=True)
                    st.markdown(f"**95% Confidence interval:** <span style='font-family: {FONT_MONO};'>[{rec['prediction']['pi_lower']:.2f}, {rec['prediction']['pi_upper']:.2f}]</span>", unsafe_allow_html=True)
                    
                    st.markdown(f"<h4 style='font-family: {FONT_SANS}; font-weight: 500; font-size: 1.1rem; margin-top: 20px;'>Rationale</h4>", unsafe_allow_html=True)
                    st.markdown(f"<div style='font-family: {FONT_SANS};'>{rec['rationale']}</div>", unsafe_allow_html=True)
                    
                else:
                    st.warning(rec["message"])
            except Exception as e:
                st.error(f"Error: {str(e)}")
    else:
        st.info("Ready to run recommendation.")

# --- TAB 3: MODEL ---
with tab3:
    st.markdown("<h3 class='hud-title'>Surrogate model</h3>", unsafe_allow_html=True)
    
    try:
        X, y, alpha = manager.get_valid_dataset()
        if len(X) >= 2:
            gp = GaussianProcessModel(alpha=alpha)
            gp.fit(X, y)
            
            cont_params = [p for p in spec.parameters if p.type in ['continuous', 'integer']]
            cat_params = [p for p in spec.parameters if p.type == 'categorical']
            
            if len(cont_params) >= 2:
                p1, p2 = cont_params[0], cont_params[1]
                
                # Slicing context (fix other dimensions)
                slice_context = st.session_state.get('last_recommendation', {})
                if not slice_context:
                    # Default slice context if no recommendation yet
                    for p in spec.parameters:
                        if p.type in ['continuous', 'integer']:
                            slice_context[p.name] = p.bounds[0]
                        else:
                            slice_context[p.name] = p.categories[0]
                            
                st.markdown(f"**Displaying 2D surface for `{p1.name}` vs `{p2.name}`.**")
                fixed_str = ", ".join([f"{k}={v}" for k, v in slice_context.items() if k not in [p1.name, p2.name]])
                if fixed_str:
                    st.markdown(f"*(Holding other dimensions fixed at: {fixed_str})*")
                
                # Create grid for the 2 continuous parameters
                grid_size = 50
                p1_vals = np.linspace(p1.bounds[0], p1.bounds[1], grid_size)
                p2_vals = np.linspace(p2.bounds[0], p2.bounds[1], grid_size)
                P1, P2 = np.meshgrid(p1_vals, p2_vals)
                
                # Build full grid to predict
                full_grid_df = pd.DataFrame()
                full_grid_df[p1.name] = P1.ravel()
                full_grid_df[p2.name] = P2.ravel()
                
                for p in spec.parameters:
                    if p.name not in [p1.name, p2.name]:
                        full_grid_df[p.name] = slice_context[p.name]
                        
                X_grid_encoded = manager._encode_X(full_grid_df)
                
                mean, std = gp.predict(X_grid_encoded, return_std=True)
                if obj_spec.direction == 'minimize':
                    mean = -mean
                    
                Z_mean = mean.reshape(P1.shape)
                Z_std = std.reshape(P1.shape)
                
                # Plotting data subset for scatter
                df_valid = manager.df[manager.df['Status'] == 'Completed'].dropna(subset=[p.name for p in spec.parameters] + [obj_spec.name])
                
                # 3D Scatter
                st.markdown("#### Raw observations")
                fig_scatter = go.Figure(data=[go.Scatter3d(
                    x=df_valid[p1.name], y=df_valid[p2.name], z=df_valid[obj_spec.name],
                    mode='markers',
                    marker=dict(size=8, color=df_valid[obj_spec.name], colorscale='Cividis', opacity=0.8)
                )])
                fig_scatter.update_layout(
                    scene=dict(xaxis_title=p1.name.capitalize(), yaxis_title=p2.name.capitalize(), zaxis_title=obj_spec.name.capitalize()),
                    height=500, margin=dict(l=0, r=0, b=0, t=0)
                )
                st.plotly_chart(fig_scatter, use_container_width=True)
                
                st.markdown(f"#### Predictive mean")
                fig_2d = go.Figure(data=go.Surface(
                    z=Z_mean, x=p1_vals, y=p2_vals,
                    colorscale='Cividis', colorbar=dict(title=f'Mean {obj_spec.name.lower()}')
                ))
                fig_2d.add_trace(go.Scatter3d(
                    x=df_valid[p1.name], y=df_valid[p2.name], z=df_valid[obj_spec.name],
                    mode='markers',
                    marker=dict(color='red', size=6, line=dict(color='white', width=1)),
                    name='Observations'
                ))
                fig_2d.update_layout(scene=dict(xaxis_title=p1.name.capitalize(), yaxis_title=p2.name.capitalize(), zaxis_title=obj_spec.name.capitalize()), height=700, margin=dict(l=0, r=0, b=0, t=0))
                st.plotly_chart(fig_2d, use_container_width=True)
                
                st.markdown("#### Uncertainty heatmap ($\sigma$)")
                fig_unc = go.Figure(data=go.Contour(
                    z=Z_std, x=p1_vals, y=p2_vals,
                    colorscale='Plasma', colorbar=dict(title='Std dev')
                ))
                fig_unc.add_trace(go.Scatter(
                    x=df_valid[p1.name], y=df_valid[p2.name], mode='markers',
                    marker=dict(color='white', size=8, line=dict(color='black', width=1)),
                    name='Observations'
                ))
                fig_unc.update_layout(xaxis_title=p1.name.capitalize(), yaxis_title=p2.name.capitalize(), height=500)
                st.plotly_chart(fig_unc, use_container_width=True)
                
                st.markdown("#### Marginal effects (1D slices)")
                cols_1d = st.columns(len(cont_params))
                for i, p in enumerate(cont_params):
                    with cols_1d[i]:
                        grid_size_1d = 100
                        p_vals_1d = np.linspace(p.bounds[0], p.bounds[1], grid_size_1d)
                        
                        full_grid_1d = pd.DataFrame()
                        full_grid_1d[p.name] = p_vals_1d
                        for other_p in spec.parameters:
                            if other_p.name != p.name:
                                full_grid_1d[other_p.name] = slice_context[other_p.name]
                                
                        X_1d_encoded = manager._encode_X(full_grid_1d)
                        mean_1d, std_1d = gp.predict(X_1d_encoded, return_std=True)
                        if obj_spec.direction == 'minimize':
                            mean_1d = -mean_1d
                            
                        pi_upper = mean_1d + 1.96 * std_1d
                        pi_lower = mean_1d - 1.96 * std_1d
                        
                        fig_1d = go.Figure()
                        fig_1d.add_trace(go.Scatter(
                            x=p_vals_1d, y=mean_1d, mode='lines', name='Mean',
                            line=dict(color='#2B6CB0')
                        ))
                        fig_1d.add_trace(go.Scatter(
                            x=np.concatenate([p_vals_1d, p_vals_1d[::-1]]),
                            y=np.concatenate([pi_upper, pi_lower[::-1]]),
                            fill='toself', fillcolor='rgba(43, 108, 176, 0.2)',
                            line=dict(color='rgba(255,255,255,0)'),
                            name='95% PI'
                        ))
                        
                        # Add observations (just project them)
                        fig_1d.add_trace(go.Scatter(
                            x=df_valid[p.name], y=df_valid[obj_spec.name],
                            mode='markers', marker=dict(color='red', size=6),
                            name='Observed'
                        ))
                        
                        fig_1d.update_layout(xaxis_title=p.name.capitalize(), yaxis_title=obj_spec.name.capitalize(), height=350, margin=dict(l=0, r=0, b=0, t=30))
                        st.plotly_chart(fig_1d, use_container_width=True)
            else:
                st.info("Model topographic analysis requires at least 2 continuous parameters.")
        else:
            st.info("Insufficient data: >= 2 completed experiments required.")
    except Exception as e:
        st.error(f"Error: {str(e)}")

# --- TAB 4: EVALUATION ---
with tab4:
    st.markdown("<h3 class='hud-title'>Evaluation</h3>", unsafe_allow_html=True)
    
    try:
        valid_df = manager.df[manager.df['Status'] == 'Completed'].dropna(subset=[obj_spec.name])
        n_completed = len(valid_df)
        
        if n_completed > 0:
            if obj_spec.direction == 'maximize':
                best_obs = valid_df[obj_spec.name].max()
            else:
                best_obs = valid_df[obj_spec.name].min()
        else:
            best_obs = 0.0
            
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"""
            <div class="metric-container">
                <div class="metric-label">Total experiments completed</div>
                <div class="metric-value">{n_completed}</div>
            </div>
            """, unsafe_allow_html=True)
        with c2:
            st.markdown(f"""
            <div class="metric-container">
                <div class="metric-label">Best observed {obj_spec.name.lower()}</div>
                <div class="metric-value">{best_obs:.2f}</div>
            </div>
            """, unsafe_allow_html=True)
            
        if n_completed > 2:
            st.markdown("#### Algorithmic convergence")
            # For dynamic simulation convergence, we'll just plot Best Observed over time
            best_history = []
            for i in range(1, n_completed + 1):
                sub_df = valid_df.iloc[:i]
                if obj_spec.direction == 'maximize':
                    best_history.append(sub_df[obj_spec.name].max())
                else:
                    best_history.append(sub_df[obj_spec.name].min())
            
            fig_conv = go.Figure()
            fig_conv.add_trace(go.Scatter(
                x=np.arange(1, n_completed + 1),
                y=best_history,
                mode='lines+markers',
                name='Best Observed',
                line=dict(color='#007BFF', width=3)
            ))
            fig_conv.update_layout(
                xaxis_title='Experiment count',
                yaxis_title=obj_spec.name.capitalize(),
                height=400
            )
            st.plotly_chart(fig_conv, use_container_width=True)
            
    except Exception as e:
        st.error(f"Evaluation error: {str(e)}")


