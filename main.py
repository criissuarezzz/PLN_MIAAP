import spacy
import pandas as pd
from sklearn.model_selection import train_test_split

# Ejecuta una sola vez si aún no tienes el modelo:
# !pip install spacy
# !python -m spacy download es_core_news_sm



CORPUS_PATH = "data/corpus.jsonl"
RANDOM_SEED = 202510 


## Función de preprocesamiento del texto
nlp = spacy.load("es_core_news_sm", disable=["parser", "ner"])

def preprocesar_documento(documento):
    """
    Preprocesa un documento en español y devuelve sus lemas normalizados.
    Elimina puntuación, espacios y palabras vacías.
    """
    doc = nlp(documento.lower())

    tokens = [
        token.lemma_
        for token in doc
        if not token.is_punct
        and not token.is_space
        and not token.is_stop
        and token.is_alpha
    ]

    return tokens


corpus_df = pd.read_json(CORPUS_PATH, lines=True)

# Muestra total de registros
print("Número total de registros en el dataset:", corpus_df.shape[0])

# Muestra las columnas del dataset
print("Columnas del dataset:", corpus_df.columns.tolist())

# Muestra las primeras filas del dataset y la distribución de categorías
print(corpus_df.head())
print("Distribución por categorías:")
print(corpus_df["tema"].value_counts())

# Calculamos el porcentaje de cada categoría
total_registros = corpus_df.shape[0]
distribucion_porcentaje = (corpus_df["tema"].value_counts() / total_registros) * 100
print("Distribución porcentual por categorías:")
print(distribucion_porcentaje)


# -------



def split_dataset(dataset= None, stratify_column= None, test_size=0.1, random_state=RANDOM_SEED):
    """ 
    Divide el dataset en conjuntos de entrenamiento y test.
    Mantiene la proporción de registros (test_size) dependiendo del valor del valor del parámetro stratify_column.

    Parámetros:
        dataset (DataFrame): El DataFrame completo a dividir.
        stratify_column (str): El nombre de la columna para estratificar.
        test_size (float): La proporción del dataset que se destina a test.
        random_state (int): Semilla para la reproducibilidad.
    """
    train_df, test_df = train_test_split(
        dataset, 
        test_size=test_size, 
        stratify= dataset[stratify_column], 
        random_state=RANDOM_SEED
    )
    return train_df, test_df


stratify_column= "tema"

# Genera los conjuntos de entrenamiento y test
train_df, test_df = split_dataset(
    dataset= corpus_df,
    test_size= 0.2, # Especificamos un 20% del total del dataset original para el conjunto de pruebas.
    stratify_column= stratify_column
)
# Muestra los datasets generados para entrenamiento y test.
print("\nConjunto de Entrenamiento:")
print(train_df[stratify_column].value_counts())
print(train_df)
print("\nConjunto de Test:")
print(test_df[stratify_column].value_counts())
print(test_df)



train_documentos_procesados = []
for doc in train_df["texto"]:
    tokens = preprocesar_documento(doc)
    train_documentos_procesados.append(" ".join(tokens))

train_df["texto_procesado"] = train_documentos_procesados

# Número de documentos de entrenamiento procesados
print(f"Número de documentos de entrenamiento procesados: {len(train_documentos_procesados)}")
print("Primeros documentos procesados:")
for _, documento in train_df.head(3).iterrows():
    print(
        f"\n{documento['doc_id']} | {documento['tema']} | "
        f"{documento['titulo']} | {documento['seccion']}"
    )
    print(documento["texto_procesado"])