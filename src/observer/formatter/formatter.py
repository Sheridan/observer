import json

from jinja2 import Environment, StrictUndefined

from observer import st
from observer.formatter.template_loader import FallbackFileSystemLoader


class Formatter:
    """Renders event messages into delivery text through Jinja2 templates."""

    def __init__(self):
        """Build the shared Jinja2 environment and the fallback-chain loader for this formatter."""
        templates_path = st.ST.options()['formatter']['templates_path']
        self._loader = FallbackFileSystemLoader(templates_path)
        # StrictUndefined turns a reference to a missing event field into a rendering error rather
        # than silently rendering empty text; autoescaping stays off so templates can embed
        # hand-written Telegram HTML and raw field values pass through verbatim.
        self._environment = Environment(loader=self._loader, undefined=StrictUndefined,
                                        autoescape=False)

    def format(self, message):
        """Render one delivery of an event without mutating the caller's message."""
        message = dict(message)
        st.ST.debugger().print("Incoming formatter", message)
        # Bind the event's output plugin for this render so the loader's fallback chain prefers
        # that plugin's templates; the ContextVar keeps this per-thread for concurrent renders.
        self._loader.output_plugin.set(message.get('output_plugin_name', ''))
        # `_all_` is the sorted, indented JSON dump of every field except the timestamp; it is
        # computed before being added to the context so the dump never includes itself.
        message['_all_'] = json.dumps(
            {key: value for key, value in message.items() if key != 'timestamp'},
            sort_keys=True, indent=4)
        template = self._environment.get_template(message['rule_name'])
        return template.render(**message)