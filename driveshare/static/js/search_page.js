// Wires the search page together. This is the `main()` from the professor's
// chatroom example: make the mediator, make each component with a reference to
// it, then register them all.
(function () {
  const mediator = new SearchPageMediator();

  mediator.register(new SearchForm(mediator, document.getElementById("search-form")));
  mediator.register(new FilterPanel(mediator, document.getElementById("filter-panel")));
  mediator.register(new ResultsList(mediator, document.getElementById("results")));
  mediator.register(new StatusBar(mediator, document.getElementById("status")));

  // show everything on first load, so the page isn't empty
  mediator.runSearch();
})();
