import contextvars
import os

from jinja2 import FileSystemLoader
from jinja2.exceptions import TemplateNotFound

# Extension appended to every template name resolved through the fallback chain.
TEMPLATE_EXTENSION = '.j2'

# Template name tried as the fallback when no rule-specific template exists.
DEFAULT_TEMPLATE_NAME = 'default'


class FallbackFileSystemLoader(FileSystemLoader):
    """Jinja2 loader that resolves each template name through the output-plugin fallback chain."""

    def __init__(self, templates_path):
        """Serve templates from templates_path, resolving every name through the fallback chain."""
        super().__init__(searchpath=templates_path, encoding='utf-8')
        # Absolute directory every candidate template path is resolved against.
        self._templates_path = templates_path
        # Output plugin of the event currently being rendered, read by the chain to prefer that
        # plugin's templates. A ContextVar keeps the value per-thread, because events render
        # concurrently from input threads and Bottle's server threads, and Formatter sets it once
        # per render so each render sees its own plugin without shared mutable state.
        self.output_plugin = contextvars.ContextVar('output_plugin', default='')

    def candidate_names(self, name):
        """Ordered template names to try for a requested name under the current output plugin."""
        plugin = self.output_plugin.get()
        names = []
        if plugin:
            names.append(os.path.join(plugin, name + TEMPLATE_EXTENSION))
        names.append(name + TEMPLATE_EXTENSION)
        if plugin:
            names.append(os.path.join(plugin, DEFAULT_TEMPLATE_NAME + TEMPLATE_EXTENSION))
        names.append(DEFAULT_TEMPLATE_NAME + TEMPLATE_EXTENSION)
        # Collapse repeats (e.g. name == "default") while keeping the chain's precedence order.
        return list(dict.fromkeys(names))

    def resolve(self, name):
        """Return the on-disk path of the first template that exists in the fallback chain."""
        for candidate in self.candidate_names(name):
            path = os.path.join(self._templates_path, candidate)
            if os.path.isfile(path):
                return path
        raise TemplateNotFound(name, self._not_found_message(name))

    def get_source(self, environment, template):
        """Load a template by resolving its name through the chain and trimming its source."""
        path = self.resolve(template)
        with open(path, encoding=self.encoding) as stream:
            contents = stream.read().strip()
        mtime = os.path.getmtime(path)

        def uptodate():
            """Whether the resolved template file still has the mtime it was loaded with."""
            try:
                return os.path.getmtime(path) == mtime
            except OSError:
                return False

        return contents, path, uptodate

    def _not_found_message(self, name):
        """Describe every chain position tried for a name so a failure names the missing paths."""
        attempted = [os.path.join(self._templates_path, candidate)
                     for candidate in self.candidate_names(name)]
        return '{0!r} not found; tried: {1}'.format(
            name, ', '.join(repr(path) for path in attempted))