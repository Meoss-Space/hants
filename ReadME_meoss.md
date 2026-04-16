HANTS nécessite R (package :  r-base) en version >4.5
ainsi que les packages se trouvant dans requirements.txt


1 - Installation de R

            ✅ 1. Ajouter le dépôt CRAN officiel
            
                    Installe d’abord les dépendances :
            
                        sudo apt update
                        sudo apt install --no-install-recommends software-properties-common dirmngr
            
                    Ajoute la clé CRAN :
            
                        sudo mkdir -p /etc/apt/keyrings
                        curl -fsSL https://cloud.r-project.org/bin/linux/ubuntu/marutter_pubkey.asc  | sudo tee /etc/apt/keyrings/cran.asc
            
                    Ahjoute le de pot
            
                        echo "deb [signed-by=/etc/apt/keyrings/cran.asc] https://cloud.r-project.org/bin/linux/ubuntu noble-cran40/"  | sudo tee /etc/apt/sources.list.d/cran.list
            
            ✅ 3. Installer R
                    
                    sudo apt update
                    sudo apt install r-base
            
            ✅ 4. Vérifier la version
                    R --version


2 - activation de l'environnement virtuel python et de OTB

    python -m venv hants_env
    source hants_env/bin/activate


3 - Installation des librairies python

    pip install -r requirements.txt

4 - Test de l'installation

    python test.py