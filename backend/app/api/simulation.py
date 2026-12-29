"""Run the simulation from the API: nothing is saved, each call is a fresh experiment."""

from typing import Annotated

from fastapi import APIRouter, Depends

from evaluation.simulation import (
    Clients,
    SimulationInput,
    SimulationResult,
    default_clients,
    simulate,
)

router = APIRouter(prefix="/simulations", tags=["simulations"])


def get_simulation_clients() -> Clients:
    return default_clients()


@router.post("", response_model=SimulationResult)
async def run_simulation(
    inputs: SimulationInput,
    clients: Annotated[Clients, Depends(get_simulation_clients)],
) -> SimulationResult:
    """Plan a synthetic traveller's day, change something, and compare the KPIs."""
    return await simulate(inputs, clients)
