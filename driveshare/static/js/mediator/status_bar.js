// Mediator pattern: ConcreteColleague for the "Searching... / 3 cars found / error" line.

// "ConcreteColleague"
class StatusBar extends UIComponent {
  constructor(mediator, el) {
    super(mediator, "statusBar");
    this.el = el;
  }

  receive(event, data) {
    this.el.classList.toggle("form-error", event === "error");
    if (event === "loading") {
      this.el.textContent = "Searching...";
    } else if (event === "count") {
      this.el.textContent = data === 1 ? "1 car found" : `${data} cars found`;
    } else if (event === "error") {
      this.el.textContent = data;
    }
  }
}
