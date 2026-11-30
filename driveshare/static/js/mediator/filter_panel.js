// Mediator pattern: ConcreteColleague for the extra filters (type + max price).

// "ConcreteColleague"
class FilterPanel extends UIComponent {
  constructor(mediator, panelEl) {
    super(mediator, "filterPanel");
    this.panel = panelEl;

    // the filters re-search as soon as they change, no button needed.
    // "change" instead of "input" so typing a price doesn't fire on every key.
    this.panel.addEventListener("change", () => this.send("filtersChanged"));
  }

  getFilters() {
    return {
      type: this.panel.querySelector("[name=type]").value,
      max_price: this.panel.querySelector("[name=max_price]").value.trim(),
    };
  }

  receive(event, data) {
    // nothing tells the filters what to do yet, but every colleague has to answer receive()
  }
}
