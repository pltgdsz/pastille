"""Point d'entree PyInstaller pour la version Windows de Pastille."""
import sys

from pastille.app import main

if __name__ == "__main__":
    sys.exit(main())
