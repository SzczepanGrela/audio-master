
import inspect


class ProcessorMeta(type):


    def __new__(
        mcs, name: str, bases: tuple, attrs: dict) -> type:

        # Skip checks for the base processor class
        if name != "BaseProcessor":
            # Validate 'name' attribute
            proc_name = attrs.get('name')
            if not isinstance(proc_name, str):
                raise TypeError(
                    f"Class '{name}' must define a string attribute 'name'."
                )

            # Validate 'description' attribute
            description = attrs.get('description')
            if not isinstance(description, str):
                raise TypeError(
                    f"Class '{name}' must define a string attribute 'description'."
                )

            # Validate 'process' method
            process_method = attrs.get('process')
            if not callable(process_method):
                raise TypeError(
                    f"Class '{name}' must implement a callable method 'process'."
                )

            # Inspect the signature of 'process'
            signature = inspect.signature(process_method)
            params = list(signature.parameters)

            # First two parameters must be 'self' and 'samples'
            if len(params) < 2 or params[0] != 'self' or params[1] != 'samples':
                raise TypeError(
                    "Method 'process' in class '{name}' must have at least parameters "
                    "'self' and 'samples' as the first two arguments."
                )

        # Return the newly created class
        return super().__new__(mcs, name, bases, attrs)
