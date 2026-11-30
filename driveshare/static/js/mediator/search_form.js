// Mediator pattern: ConcreteColleague for location + dates.

// "ConcreteColleague"
class SearchForm extends UIComponent {
  constructor(mediator, formEl) {
    super(mediator, "searchForm");
    this.form = formEl;
    this.button = formEl.querySelector("button[type=submit]");

    this.form.addEventListener("submit", (e) => {
      e.preventDefault(); // the mediator runs the search with fetch, so no page reload
      this.send("search");
    });
  }

  getCriteria() {
    const f = this.form.elements;
    return { location: f.location.value.trim(), start: f.start.value, end: f.end.value };
  }

  receive(event, data) {
    if (event === "busy") {
      // stop double-submits while a search is still running
      this.button.disabled = data;
    }
  }
}
