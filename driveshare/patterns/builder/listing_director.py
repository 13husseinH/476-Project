"""Builder pattern: the Director, which knows the order the steps run in."""


# "Director"
class ListingDirector:
    """Our version of `Shop` in the slides. It runs the build steps in a fixed
    order and doesn't care which concrete builder it's given."""

    def construct(self, builder):
        builder.build_details()
        builder.build_location()
        builder.build_price()
        builder.build_availability()
        builder.build_extras()
