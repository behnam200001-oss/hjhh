from .cpu_searcher import CPUSearcher
from .gpu_searcher import GPUSearcher
from .hybrid_searcher import HybridSearcher

class SearcherFactory:
    @staticmethod
    def create_searcher(args, address_db, hardware_info, resource_manager):
        """Create appropriate searcher based on mode and hardware"""
        mode = args.mode.lower()
        
        if mode == 'auto':
            if hardware_info['gpu']['cuda']['available'] or hardware_info['gpu']['opencl']['available']:
                if hardware_info['cpu']['cores'] > 1:
                    mode = 'hybrid'
                else:
                    mode = 'gpu'
            else:
                mode = 'cpu'
        
        if mode == 'cpu':
            return CPUSearcher(args, address_db, hardware_info, resource_manager)
        elif mode == 'gpu':
            return GPUSearcher(args, address_db, hardware_info, resource_manager)
        elif mode == 'hybrid':
            return HybridSearcher(args, address_db, hardware_info, resource_manager)
        else:
            raise ValueError(f"Unknown search mode: {mode}")