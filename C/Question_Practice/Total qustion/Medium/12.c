#include <stdio.h>

int main()
{
    int weight;
    float height, BMI;

    printf("Enter your weight(KG) and height(CM) both:\n");
    scanf("%d %f", &weight, &height);

    height = height / 100;

    BMI = weight / (height * height);
    printf("BMI = %.2f\n", BMI);
    if (BMI < 18.5)
        printf("Underweight");
    else if (BMI < 25)
        printf("Normal");
    else if (BMI < 30)
        printf("Overweight");
    else
        printf("Obese");

    return 0;
}