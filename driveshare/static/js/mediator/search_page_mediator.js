// Mediator pattern: the ConcreteMediator for the search page. Like Chatroom in
// the slides, it's the only thing that knows all the components. When one of
// them reports an event, this decides what everyone else should do about it.

// "ConcreteMediator"
class SearchPageMediator extends SearchMediator {
  constructor() {
    super();
    this.components = {};
  }

  register(component) {
    this.components[component.name] = component;
  }

  notify(sender, event, data) {
    // the form and the filters both lead to the same place: run the search again
    if (event === "search" || event === "filtersChanged") {
      this.runSearch();
    }
  }

  async runSearch() {
    const { searchForm, filterPanel, resultsList, statusBar } = this.components;
    const criteria = { ...searchForm.getCriteria(), ...filterPanel.getFilters() };

    // quick check here, so obviously bad dates don't make a round trip.
    // The server checks again anyway.
    if ((criteria.start && !criteria.end) || (!criteria.start && criteria.end)) {
      return this.showError("Pick both a start and an end date.");
    }
    if (criteria.start && criteria.end <= criteria.start) {
      return this.showError("The end date has to be after the start date.");
    }

    statusBar.receive("loading");
    searchForm.receive("busy", true);
    try {
      // drop empty values so the URL only has the filters actually in use
      const params = new URLSearchParams(Object.entries(criteria).filter(([, v]) => v));
      const res = await fetch(`/api/search?${params}`, { headers: { Accept: "application/json" } });
      const body = await res.json();
      if (!res.ok) {
        return this.showError(body.error);
      }
      resultsList.receive("results", body.results);
      statusBar.receive("count", body.count);
    } catch (err) {
      this.showError("Couldn't reach the server. Try again in a moment.");
    } finally {
      searchForm.receive("busy", false);
    }
  }

  showError(message) {
    this.components.resultsList.receive("clear");
    this.components.statusBar.receive("error", message);
  }
}
