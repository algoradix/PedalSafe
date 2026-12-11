from flask import Flask, render_template, request

from scripts import routing
from scripts.main_b_mod import generate_route
from scripts.maps import base_map

# Loaded once at startup; fails fast if the build command hasn't been run.
street_network = routing.load_network(routing.NETWORK_PATH)

app = Flask(__name__)

@app.route("/", methods=('GET', 'POST'))
def root():

    if request.method == 'POST':
        origin_address = request.form['origin']
        destination_address = request.form['destination']
        route = generate_route(street_network, origin_address, destination_address)
        return render_template("index.html",
                               route_map=route[0],
                               route_distance_and_time=route[1],
                               origin_address=origin_address,
                               destination_address=destination_address)

    # GET return
    return render_template("index.html", route_map=base_map())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=True)
