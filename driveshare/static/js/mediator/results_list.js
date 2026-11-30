// Mediator pattern: ConcreteColleague that shows the matching cars.

// "ConcreteColleague"
class ResultsList extends UIComponent {
  constructor(mediator, listEl) {
    super(mediator, "resultsList");
    this.list = listEl;
  }

  receive(event, data) {
    if (event === "results") {
      this.render(data);
    } else if (event === "clear") {
      this.list.replaceChildren();
    }
  }

  render(cars) {
    // built with DOM calls instead of innerHTML, so a listing called
    // "<script>" shows up as text instead of running
    const items = cars.map((car) => {
      const li = document.createElement("li");
      li.className = "car-card";
      const title = document.createElement("a");
      title.href = car.url;
      title.textContent = car.title;
      const h3 = document.createElement("h3");
      h3.append(title);
      const price = document.createElement("p");
      price.className = "price";
      price.textContent = `${car.price} / day`;
      const meta = document.createElement("p");
      meta.className = "muted";
      meta.textContent = `${car.location} · ${car.type}`;
      li.append(h3, price, meta);
      return li;
    });
    this.list.replaceChildren(...items);
  }
}
