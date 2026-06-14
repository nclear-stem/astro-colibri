"""Plugin system for extending the REPL with custom commands and hooks."""

import importlib
import inspect
import pkgutil
from pathlib import Path
from typing import Any, Callable


class Plugin:
    """Base class for all plugins. Subclass and override hooks/commands as needed."""

    name: str = ""
    version: str = "1.0"

    def on_load(self, shell: Any) -> None:
        """Called when the plugin is loaded into the shell environment."""

    def on_unload(self) -> None:
        """Called when the plugin is unloaded from the shell."""

    def get_hooks(self) -> dict[str, list[Callable]]:
        """Return a mapping of hook names to lists of handler callables."""
        return {}

    def get_commands(self) -> dict[tuple[str, str], Callable]:
        """Return a mapping of ``(mode, command_name)`` to handler callables."""
        return {}


class PluginManager:
    """Manages discovery, registration, and lifecycle of plugins."""

    def __init__(self):
        """Initialise empty plugin, command, and hook registries."""
        self._plugins: dict[str, Plugin] = {}
        self._commands: dict[tuple[str, str], Callable] = {}
        self._hooks: dict[str, list[Callable]] = {}

    @property
    def plugins(self) -> dict[str, Plugin]:
        """Return a shallow copy of the registered plugins."""
        return dict(self._plugins)

    def load_plugin(self, plugin: Plugin) -> None:
        """Register *plugin* by name without initialising it."""
        name = plugin.name or plugin.__class__.__name__
        if name in self._plugins:
            return
        self._plugins[name] = plugin

    def init_plugin(self, plugin: Plugin, shell: Any) -> None:
        """Register *plugin* and wire up its commands and hooks."""
        name = plugin.name or plugin.__class__.__name__
        plugin.on_load(shell)
        for (mode, cmd), handler in plugin.get_commands().items():
            self._commands[(mode, cmd)] = handler
        for hook_name, handlers in plugin.get_hooks().items():
            self._hooks.setdefault(hook_name, []).extend(handlers)
        self._plugins[name] = plugin

    def unload_plugin(self, name: str) -> None:
        """Unregister plugin *name* and remove its commands from the dispatch table."""
        plugin = self._plugins.pop(name, None)
        if plugin is None:
            return
        plugin.on_unload()
        keys_to_remove = [
            k for k, v in self._commands.items() if inspect.ismethod(v) and v.__self__ is plugin
        ]
        for k in keys_to_remove:
            del self._commands[k]

    def dispatch(self, mode: str, command: str, *args: Any, **kwargs: Any) -> Any:
        """Look up a ``(mode, command)`` handler and call it, or fall back to ``(*, command)``."""
        handler = self._commands.get((mode, command))
        if handler is not None:
            return handler(*args, **kwargs)
        handler = self._commands.get(("*", command))
        if handler is not None:
            return handler(*args, **kwargs)
        return None

    def get_command(self, mode: str, command: str) -> Callable | None:
        """Return the callable registered for ``(mode, command)``, or None."""
        return self._commands.get((mode, command)) or self._commands.get(("*", command))

    def run_hooks(self, hook_name: str, *args: Any, **kwargs: Any) -> None:
        """Execute all handlers registered under *hook_name*."""
        for hook in self._hooks.get(hook_name, []):
            hook(*args, **kwargs)

    def discover_plugins(self, path: str | Path | None = None) -> list[Plugin]:
        """Scan *path* (default ``<package>/plugins/``) for Plugin subclasses and instantiate them."""
        discovered = []
        search_path = path or Path(__file__).resolve().parent / "plugins"
        search_path = Path(search_path)
        if not search_path.is_dir():
            return discovered
        for mod_info in pkgutil.iter_modules([str(search_path)]):
            try:
                mod = importlib.import_module(f"plugins.{mod_info.name}")
                for attr_name in dir(mod):
                    attr = getattr(mod, attr_name)
                    if isinstance(attr, type) and issubclass(attr, Plugin) and attr is not Plugin:
                        discovered.append(attr())
            except Exception:
                pass
        return discovered
