import os
import sys
import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any

def get_project_root() -> Path:
    """Get the project root directory"""
    return Path(__file__).parent.parent

def load_config(config_file: Optional[str] = None) -> Dict[str, Any]:
    """Load configuration from file"""
    if config_file is None:
        config_file = get_project_root() / "config.json"
    
    default_config = {
        "general": {
            "mode": "auto",
            "bitcoin": True,
            "evm": True,
            "search_type": "all",
            "random": True,
            "incremental": False,
            "start_key": "1",
            "end_key": "",
            "step": 1,
            "batch_size": 100000,
            "address_file": "addresses.txt",
            "output_file": "found.txt",
            "report_interval": 5,
            "disable_progress": False
        },
        "performance": {
            "max_memory": 0,
            "threads": 0,
            "gpu_devices": "all"
        },
        "advanced": {
            "cache_size": 1000,
            "save_interval": 10000,
            "resume": True,
            "verbose": False
        }
    }
    
    if config_file.exists():
        try:
            with open(config_file, 'r') as f:
                user_config = json.load(f)
                
                # Merge with default config
                for section in default_config:
                    if section in user_config:
                        for key in default_config[section]:
                            if key in user_config[section]:
                                default_config[section][key] = user_config[section][key]
                
                return default_config
        except Exception as e:
            print(f"Error loading config file: {e}. Using default configuration.")
    
    return default_config

def save_config(config: Dict[str, Any], config_file: Optional[str] = None) -> bool:
    """Save configuration to file"""
    if config_file is None:
        config_file = get_project_root() / "config.json"
    
    try:
        with open(config_file, 'w') as f:
            json.dump(config, f, indent=4)
        return True
    except Exception as e:
        print(f"Error saving config file: {e}")
        return False

def format_time(seconds: float) -> str:
    """Format time in a human-readable format"""
    if seconds < 1:
        return f"{seconds*1000:.2f} ms"
    elif seconds < 60:
        return f"{seconds:.2f} seconds"
    elif seconds < 3600:
        return f"{seconds/60:.2f} minutes"
    else:
        return f"{seconds/3600:.2f} hours"

def format_size(size_bytes: int) -> str:
    """Format size in a human-readable format"""
    if size_bytes == 0:
        return "0 B"
    
    size_names = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(size_bytes)
    
    while size >= 1024 and i < len(size_names) - 1:
        size /= 1024
        i += 1
    
    return f"{size:.2f} {size_names[i]}"

def progress_bar(iteration: int, total: int, length: int = 50, prefix: str = '', suffix: str = '') -> str:
    """Create a text progress bar"""
    percent = ("{0:.1f}").format(100 * (iteration / float(total)))
    filled_length = int(length * iteration // total)
    bar = '█' * filled_length + '-' * (length - filled_length)
    return f'\r{prefix} |{bar}| {percent}% {suffix}'

def estimate_time_remaining(start_time: float, current: int, total: int) -> str:
    """Estimate time remaining based on current progress"""
    if current == 0:
        return "Unknown"
    
    elapsed = time.time() - start_time
    rate = current / elapsed
    remaining = (total - current) / rate
    
    return format_time(remaining)

def create_directory(path: str) -> bool:
    """Create directory if it doesn't exist"""
    try:
        os.makedirs(path, exist_ok=True)
        return True
    except Exception as e:
        print(f"Error creating directory {path}: {e}")
        return False

def get_timestamp() -> str:
    """Get current timestamp in a standardized format"""
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

def is_running_in_jupyter() -> bool:
    """Check if running in a Jupyter notebook"""
    try:
        from IPython import get_ipython
        return get_ipython() is not None
    except ImportError:
        return False

def jupyter_progress_bar(iteration: int, total: int, description: str = "Processing"):
    """Display progress bar in Jupyter notebook"""
    if not is_running_in_jupyter():
        return
    
    try:
        from IPython.display import display, clear_output
        import html
        
        percent = 100 * (iteration / float(total))
        bar = '█' * int(percent) + '-' * (100 - int(percent))
        
        html_code = f"""
        <div style="width: 100%; background: #f0f0f0; border-radius: 5px; padding: 3px;">
            <div style="width: {percent}%; background: #4caf50; height: 20px; border-radius: 3px;"></div>
        </div>
        <p style="text-align: center;">{description}: {iteration}/{total} ({percent:.2f}%)</p>
        """
        
        if iteration == 0:
            display(html.HTML(html_code))
        else:
            clear_output(wait=True)
            display(html.HTML(html_code))
            
        if iteration == total:
            clear_output(wait=True)
    except:
        pass