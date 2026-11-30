# Local model cache

`MODEL_DIR=../models` stores development-only model downloads here. Weights are ignored by Git. Docker caches weights inside the backend image automatically using `prepare_models.py`; judges do not need to place files in this folder.
