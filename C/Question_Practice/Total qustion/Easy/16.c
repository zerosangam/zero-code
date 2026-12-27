#include <stdio.h>

int main()
{
    int c;
    printf("Enter your  temperature from Celsius : \n");
    scanf("%d", &c);

    float F = (c - 32) * 5 / 9;
    printf("The Fahrenheit to Celsius : %f", F);

    return 0;
}