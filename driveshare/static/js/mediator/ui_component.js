// Mediator pattern: the Colleague base class. Like the abstract User in the
// slides, every component holds a reference to the mediator and talks only to it.

// "Colleague"
class UIComponent {
  constructor(mediator, name) {
    this.mediator = mediator;
    this.name = name; // the mediator uses this to look components up
  }

  // tell the mediator something happened. Never call another component directly.
  send(event, data) {
    this.mediator.notify(this, event, data);
  }

  // the mediator calls this when it needs this component to do something
  receive(event, data) {
    throw new Error(`${this.name} doesn't handle "${event}"`);
  }
}
