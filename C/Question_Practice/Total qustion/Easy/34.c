#include <stdio.h>

int main()
{
    int a, b;
    printf("Enter your Age : \n");
    scanf("%d", &a);
    if (a < 18)
    {
        printf("App ko driving kerni ke anumati hai \n");
        return 0;
    }
    else
    {
        printf("Do you have a licence(yes=1 or no =0 ) : \n");

        if (scanf("%d", &b) != 1)
        {
            printf("Invlid input only number alloude : \n");
            return 0;
        }

        if (a >= 18 && b == 1)
        {
            printf("App ko driving kerni ke anumati hai \n");
        }
        else
            printf("App ko driving kerni ke anumati nahi hai \n");
    }

    return 0;
}