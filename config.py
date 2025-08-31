import json
import os
from pathlib import Path

class Config:
    def __init__(self):
        self.config_path = Path(__file__).parent / "config.json"
        self.default_config = {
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
        self.config = self.load_config()
    
    def load_config(self):
        """Load configuration from file or use defaults"""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r') as f:
                    return json.load(f)
            except:
                return self.default_config
        return self.default_config
    
    def save_config(self):
        """Save configuration to file"""
        with open(self.config_path, 'w') as f:
            json.dump(self.config, f, indent=4)
    
    def get(self, section, key, default=None):
        """Get configuration value"""
        if section in self.config and key in self.config[section]:
            return self.config[section][key]
        elif section in self.default_config and key in self.default_config[section]:
            return self.default_config[section][key]
        return default
    
    def set(self, section, key, value):
        """Set configuration value"""
        if section not in self.config:
            self.config[section] = {}
        self.config[section][key] = value