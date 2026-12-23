from observer import st
from observer.threadhelper import ThreadHelper
from bottle import Bottle, request, response


class WebhookHelper(ThreadHelper, Bottle):
    def __init__(self, interface, port, path):
        ThreadHelper.__init__(self)
        Bottle.__init__(self)
        self._interface = interface
        self._port = port
        self.route(path, ['POST'], self._webhook)

    def _webhook(self):
        """Read the POST body, hand it to the input's handler, and answer with the status it returned."""
        status = self.webhook(request.body.read())
        if status is not None:
            response.status = status

    def webhook(self, body):
        """Placeholder for inputs that forgot to implement a handler; the request is accepted as usual."""
        print("You forgot to implement the hook method")
        st.ST.debugger().print('Incoming body', body)

    def threaded(self):
        Bottle.run(self, host=self._interface, port=self._port)
