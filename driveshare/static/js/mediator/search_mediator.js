// Mediator pattern: the Mediator interface for the search page.
// JS has no real interfaces, so this is a base class whose methods throw if a
// subclass forgets to override them. Same idea as ChatroomMediator in the slides.

// "Mediator"
class SearchMediator {
  // like addUser(user): a component joins the page's conversation
  register(component) {
    throw new Error("register() not implemented");
  }

  // like sendMessage(message, sender): a component reports that something
  // happened, and the mediator decides who else needs to hear about it
  notify(sender, event, data) {
    throw new Error("notify() not implemented");
  }
}
