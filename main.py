# Run the Flower Delivery KBS project.

from engine import FlowerDeliveryEngine


if __name__ == "__main__":
    
    flowers = ["rose", "tolip", "orchid", "goliat_rose"]
    flower_colors = {
        "rose": ["red", "pink", "white", "yellow", "burgundy"],
        "tolip": ["red", "yellow", "purple", "orange", "green", "mauve", "violet"],
        "orchid": ["purple", "white", "pink", "light_pink"],
        "goliat_rose": ["gold", "light_pink", "yellow"]
    }
    
    engine = FlowerDeliveryEngine(
        flowers, flower_colors
    )

    engine.reset()
    engine.run()
